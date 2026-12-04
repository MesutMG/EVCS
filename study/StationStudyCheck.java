import java.util.ArrayList;
import java.util.List;

public final class StationStudyCheck {
    private static StationStudy.EV ev(int id, double time, double patience) {
        return new StationStudy.EV(id, time, 0, .05, .80, patience, 0);
    }

    private static List<StationStudy.EV> initialDemand() {
        List<StationStudy.EV> demand = new ArrayList<>();
        for (int id = 1; id <= 6; id++) demand.add(ev(id, 0, 500));
        return demand;
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        var demand = initialDemand();
        demand.add(ev(7, 1, 10));
        demand.add(ev(8, 2, 500));
        demand.add(ev(9, 3, 500));
        var base = new StationStudy.Model(false, 2, demand);
        base.advance(11);
        check(base.balked == 1 && base.reneged == 1 && base.waiting() == 1, "Base loss accounting");
        check(Math.abs(base.energy - 12.1) < 1e-8 && base.completedEnergy == 0,
              "Unfinished-session energy must be included in delivered energy");
        base.advance(120);
        check(base.served == 2 && base.started == 7 && base.waiting() == 0, "Base FIFO dispatch");
        check(base.chargers.stream().anyMatch(charger -> charger.ev != null && charger.ev.id() == 8),
              "The surviving queued EV must start");

        demand = initialDemand();
        for (int id = 7; id <= 9; id++) demand.add(ev(id, id - 6, 500));
        var alternative = new StationStudy.Model(true, 3, demand);
        alternative.advance(120);
        check(alternative.lanes.get(StationStudy.AC).size() == 2
              && alternative.lanes.get(StationStudy.AC).peekFirst().id() == 7
              && alternative.lanes.get(StationStudy.DC).isEmpty(),
              "A DC charger must serve the DC queue while the AC queue preserves its order");
        check(alternative.chargers.stream().anyMatch(charger -> charger.ev != null && charger.ev.id() == 8),
              "The DC queue's lead EV must start");

        var randomDemand = StationStudy.generate(-3285497266302584319L);
        var continuous = new StationStudy.Model(true, 10, randomDemand);
        var sampled = new StationStudy.Model(true, 10, randomDemand);
        continuous.advance(StationStudy.HORIZON);
        for (int minute = 0; minute <= StationStudy.HORIZON; minute++) sampled.advance(minute);
        double[] expected = continuous.metrics(), actual = sampled.metrics();
        for (int metric = 0; metric < expected.length; metric++) {
            check(Math.abs(expected[metric] - actual[metric]) < 1e-8,
                  "Dashboard sampling must preserve metric " + metric);
        }
        System.out.println("Passed queue capacity, timeout, FIFO, separate-lane, energy, and sampling checks.");
    }
}
