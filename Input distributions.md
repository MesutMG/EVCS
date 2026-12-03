
1. **EV arrivals** — Poisson arrivals for each hour of the day with exponential interarrival times. The daily expected arrival count follows a triangular distribution (minimum 150, mode 200, maximum 250). The hourly arrival rate doubles from 07:00 to 10:00 and from 17:00 to 20:00.
2. **Battery capacity** — Categorical distribution. The probabilities are 35% for 40 kWh, 45% for 90 kWh, and 20% for 120 kWh.
3. **Initial state of charge** — Categorical distribution for each type of battery capacity with the probabilities below.

   | Battery capacity | 5% charge | 40% charge | 55% charge |
   |---|---:|---:|---:|
   | 40 kWh | 40% | 35% | 25% |
   | 90 kWh | 33% | 33% | 33% |
   | 120 kWh | 25% | 35% | 40% |

4. **EV patience** — Triangular distribution (minimum 5, mode 15, maximum 30 minutes).
5. **EV Charging point selection** — Bernoulli distribution. The probabilities of DC charge point selection while both types have at least one empty point is determined by vehicle type. These are: 30% for 40kWh, 60% for 90kWh, 85% for 120kWh. 
6. **Charging power** — Deterministic and constant throughout the run. AC is 9 kW and DC is 15 kW.