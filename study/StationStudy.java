public final class StationStudy {
    static final int AC = 0, DC = 1;
    static final double HORIZON = 72 * 60;
    static final double[] POWER = {9, 15};
    static final double[] BATTERY = {40, 90, 120};
    static final double[] EV_LIMIT = {50, 100, 150};
    static final double[] DC_PREFERENCE = {.30, .60, .85};
    static final double[][] SOC_THRESHOLDS = {{.40, .75}, {1.0 / 3, 2.0 / 3}, {.25, .60}};
    static final String HEADERS = "mean_wait_min,ac_util_pct,dc_util_pct,balk_pct,renege_pct,"
        + "energy_delivered_kwh,completed_energy_kwh,mean_queue,max_queue,arrivals,served,"
        + "balked,reneged,started,waiting_end,charging_end,interarrival_sum_min,mean_interarrival_min";

    record EV(int id, double arrival, int category, double initialSOC, double targetSOC,
              double patience, double preference) {
        double deadline() { return arrival + patience; }
        double energy() { return BATTERY[category] * (targetSOC - initialSOC); }
        double power(double ratedPower) { return Math.min(ratedPower, EV_LIMIT[category]); }
    }

    enum EventType { COMPLETE, EXPIRE, ARRIVE }

    record Event(double time, EventType kind, EV ev, int charger) implements Comparable<Event> {
        public int compareTo(Event other) {
            int order = Double.compare(time, other.time);
            if (order != 0) return order;
            order = kind.compareTo(other.kind);
            return order == 0 ? Integer.compare(ev.id, other.ev.id) : order;
        }
    }

    static final class Charger {
        final int type;
        final double ratedPower;
        EV ev;

        Charger(int type, double ratedPower) {
            this.type = type;
            this.ratedPower = ratedPower;
        }

        boolean free() { return ev == null; }
    }

    static final class Model {
        final int capacity;
        final boolean alternative;
        final java.util.List<Charger> chargers = new java.util.ArrayList<>();
        final java.util.ArrayDeque<EV> shared = new java.util.ArrayDeque<>();
        final java.util.List<java.util.ArrayDeque<EV>> lanes =
            java.util.List.of(new java.util.ArrayDeque<>(), new java.util.ArrayDeque<>());
        final java.util.PriorityQueue<Event> events = new java.util.PriorityQueue<>();
        final double[] busyMinutes = new double[2];
        final int[] chargerCount;
        double time, queueArea, energy, completedEnergy, waitSum, firstArrival, lastArrival;
        int arrivals, balked, reneged, started, served, maxQueue;

        Model(boolean alternative, int capacity, java.util.List<EV> demand) {
            this(alternative, capacity, demand, POWER[AC], POWER[DC]);
        }

        Model(boolean alternative, int capacity, java.util.List<EV> demand, double acPower, double dcPower) {
            if (capacity < 0) throw new IllegalArgumentException("Queue capacity must be nonnegative");
            if (!(acPower > 0 && dcPower > 0 && Double.isFinite(acPower) && Double.isFinite(dcPower))) {
                throw new IllegalArgumentException("Charger powers must be positive and finite");
            }
            this.alternative = alternative;
            this.capacity = capacity;
            chargerCount = alternative ? new int[]{2, 4} : new int[]{4, 2};
            for (int type = AC; type <= DC; type++) {
                for (int i = 0; i < chargerCount[type]; i++) {
                    chargers.add(new Charger(type, type == AC ? acPower : dcPower));
                }
            }
            for (EV ev : demand) events.add(new Event(ev.arrival, EventType.ARRIVE, ev, -1));
        }

        int waiting() { return shared.size() + lanes.get(AC).size() + lanes.get(DC).size(); }

        int busy() {
            int count = 0;
            for (Charger charger : chargers) if (!charger.free()) count++;
            return count;
        }

        int idleCharger(int type) {
            for (int i = 0; i < chargers.size(); i++) {
                Charger charger = chargers.get(i);
                if (charger.type == type && charger.free()) return i;
            }
            return -1;
        }

        int preferredType(EV ev) { return ev.preference < DC_PREFERENCE[ev.category] ? DC : AC; }

        int availableCharger(EV ev) {
            int preferred = preferredType(ev);
            int charger = idleCharger(preferred);
            return charger >= 0 ? charger : idleCharger(1 - preferred);
        }

        void advance(double limit) {
            if (limit < time || limit > HORIZON) throw new IllegalArgumentException("Invalid observation time");
            while (!events.isEmpty() && events.peek().time <= limit) {
                Event event = events.poll();
                integrate(event.time);
                switch (event.kind) {
                    case ARRIVE -> arrive(event.ev);
                    case EXPIRE -> expire(event.ev);
                    case COMPLETE -> finish(event.charger);
                }
                if (arrivals != balked + reneged + waiting() + started || started != served + busy()
                        || waiting() > capacity) {
                    throw new IllegalStateException("Station accounting failed at minute " + time);
                }
            }
            integrate(limit);
        }

        void integrate(double until) {
            double elapsed = until - time;
            queueArea += waiting() * elapsed;
            for (Charger charger : chargers) {
                if (!charger.free()) {
                    busyMinutes[charger.type] += elapsed;
                    energy += charger.ev.power(charger.ratedPower) * elapsed / 60;
                }
            }
            time = until;
        }

        void arrive(EV ev) {
            if (arrivals++ == 0) firstArrival = time;
            lastArrival = time;
            int charger = availableCharger(ev);
            if (charger >= 0) {
                start(ev, charger);
            } else if (waiting() >= capacity) {
                balked++;
            } else {
                if (alternative) {
                    // Commit to one lane. Its vehicles cannot use the other lane's chargers.
                    int lane = lanes.get(AC).size() <= lanes.get(DC).size() ? AC : DC;
                    lanes.get(lane).addLast(ev);
                } else {
                    shared.addLast(ev);
                }
                maxQueue = Math.max(maxQueue, waiting());
                events.add(new Event(ev.deadline(), EventType.EXPIRE, ev, -1));
            }
        }

        void start(EV ev, int index) {
            Charger charger = chargers.get(index);
            charger.ev = ev;
            started++;
            waitSum += time - ev.arrival;
            double duration = 60 * ev.energy() / ev.power(charger.ratedPower);
            events.add(new Event(time + duration, EventType.COMPLETE, ev, index));
        }

        void expire(EV ev) {
            if (shared.remove(ev) || lanes.get(AC).remove(ev) || lanes.get(DC).remove(ev)) reneged++;
        }

        void finish(int index) {
            Charger charger = chargers.get(index);
            completedEnergy += charger.ev.energy();
            charger.ev = null;
            served++;
            EV next = (alternative ? lanes.get(charger.type) : shared).pollFirst();
            if (next != null) start(next, index);
        }

        double[] metrics() {
            double gaps = arrivals > 1 ? lastArrival - firstArrival : 0;
            return new double[]{
                ratio(waitSum, started), 100 * ratio(busyMinutes[AC], chargerCount[AC] * time),
                100 * ratio(busyMinutes[DC], chargerCount[DC] * time), 100 * ratio(balked, arrivals),
                100 * ratio(reneged, arrivals), energy, completedEnergy, ratio(queueArea, time),
                maxQueue, arrivals, served, balked, reneged, started, waiting(), busy(), gaps,
                ratio(gaps, arrivals - 1)
            };
        }

        String summary() {
            double[] output = metrics();
            return String.format(java.util.Locale.ROOT,
                "Arrived %d   Served %d   Balked %d   Reneged %d%n"
                + "Waiting %d   Charging %d   Peak queue %d%n"
                + "AC lane %d   DC lane %d   Shared lane %d%n"
                + "Mean wait %.2f min   Mean queue %.2f EV%n"
                + "AC utilization %.1f%%   DC utilization %.1f%%%n"
                + "Balking %.1f%%   Reneging %.1f%%%n"
                + "Delivered %.1f kWh   Completed sessions %.1f kWh%n"
                + "Interarrival sum %.2f min   Mean gap %.2f min",
                arrivals, served, balked, reneged, waiting(), busy(), maxQueue,
                lanes.get(AC).size(), lanes.get(DC).size(), shared.size(),
                output[0], output[7], output[1], output[2], output[3], output[4],
                output[5], output[6], output[16], output[17]);
        }
    }

    static double ratio(double numerator, double denominator) {
        return denominator > 0 ? numerator / denominator : 0;
    }

    static double triangular(java.util.Random rng, double min, double mode, double max) {
        double u = rng.nextDouble();
        return u < (mode - min) / (max - min)
            ? min + Math.sqrt(u * (max - min) * (mode - min))
            : max - Math.sqrt((1 - u) * (max - min) * (max - mode));
    }

    static java.util.List<EV> generate(long seed) {
        java.util.Random arrivals = new java.util.Random(seed);
        java.util.Random attributes = new java.util.Random(seed ^ 0x6A09E667F3BCC909L);
        java.util.List<EV> demand = new java.util.ArrayList<>();
        for (int day = 0; day < 3; day++) {
            double total = triangular(arrivals, 150, 200, 250);
            for (int hour = 0; hour < 24; hour++) {
                boolean peak = (hour >= 7 && hour < 10) || (hour >= 17 && hour < 20);
                double rate = total * (peak ? 2 : 1) / (30 * 60);
                double time = 0;
                while ((time += -Math.log1p(-arrivals.nextDouble()) / rate) < 60) {
                    double categoryDraw = attributes.nextDouble();
                    int category = categoryDraw < .35 ? 0 : categoryDraw < .80 ? 1 : 2;
                    double socDraw = attributes.nextDouble();
                    double initial = socDraw < SOC_THRESHOLDS[category][0] ? .05
                        : socDraw < SOC_THRESHOLDS[category][1] ? .40 : .55;
                    demand.add(new EV(demand.size() + 1, day * 1440 + hour * 60 + time, category,
                        initial, triangular(attributes, .80, .90, 1), triangular(attributes, 5, 15, 30),
                        attributes.nextDouble()));
                }
            }
        }
        return demand;
    }

    static String csvRow(long seed, String design, double[] metrics) {
        StringBuilder row = new StringBuilder().append(seed).append(',').append(design);
        for (double metric : metrics) row.append(',').append(metric);
        return row.toString();
    }

    public static void main(String[] args) {
        int replications = args.length > 0 ? Integer.parseInt(args[0]) : 50;
        int queueCapacity = args.length > 1 ? Integer.parseInt(args[1]) : 10;
        double acPower = args.length > 2 ? Double.parseDouble(args[2]) : POWER[AC];
        double dcPower = args.length > 3 ? Double.parseDouble(args[3]) : POWER[DC];
        if (replications < 2) throw new IllegalArgumentException("At least two paired replications are required");
        System.out.println("seed,design," + HEADERS);
        // Mix sequential replication indices before seeding java.util.Random.
        java.util.Random seeds = new java.util.Random(3081);
        for (int i = 0; i < replications; i++) {
            long seed = seeds.nextLong();
            java.util.List<EV> demand = generate(seed);
            for (boolean alternative : new boolean[]{false, true}) {
                Model model = new Model(alternative, queueCapacity, demand, acPower, dcPower);
                model.advance(HORIZON);
                System.out.println(csvRow(seed, alternative ? "Alternative" : "Base", model.metrics()));
            }
        }
    }
}
