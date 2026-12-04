# Study inputs

These inputs govern the 72-hour experiment in `EVCS_Study.alp` and `study/StationStudy.java`.

## External inputs

1. **EV arrivals.** Draw expected station arrivals per day from Triangular(150, 200, 250). Generate Poisson arrivals with a constant rate inside each hour. For hour weight `w`, the rate per minute is `dailyExpected * w / (30 * 60)`. Use weight 2 from 07:00 to 10:00 and from 17:00 to 20:00, and weight 1 otherwise. Generate exponential gaps with `-log(1-U) / rate`, restarting at every hour boundary.
2. **Battery capacity and maximum EV charging rate.** Sample 40, 90 or 120 kWh with probabilities 35%, 45% and 20%. The EV's maximum charging rates are 50, 100 and 150 kW respectively.
3. **Initial state of charge.** Sample from these conditional distributions.

   | Battery capacity | 5% charge | 40% charge | 55% charge |
   | --- | --- | --- | --- |
   | 40 kWh | 40% | 35% | 25% |
   | 90 kWh | 1/3 | 1/3 | 1/3 |
   | 120 kWh | 25% | 35% | 40% |

4. **Target state of charge.** Triangular(0.80, 0.90, 1.00), using the target already present in the road model.
5. **EV patience.** Triangular(5, 15, 30) minutes from station arrival.
6. **Charging preference.** When both types are available, the probability of choosing DC is 30%, 60% or 85% for 40, 90 or 120 kWh vehicles. Use the only available charger type when the preferred type is busy.

## Design inputs

- **Base.** Four AC chargers, two DC chargers, and one FIFO queue.
- **Alternative.** Two AC chargers, four DC chargers, and an independent FIFO queue for each charger type. When all chargers are busy, choose the shorter lane and break ties toward AC.
- **Waiting capacity.** Ten waiting spaces in total for either design, with sensitivity runs at zero, five and fifteen spaces.
- **Rated power.** 9 kW AC and 15 kW DC, with a sensitivity run at 30 kW DC. Actual power is capped by the vehicle's maximum rate.
- **Energy and service.** Requested energy in kWh is `batteryKWh * (targetSOC - initialSOC)`. Charging duration in minutes is `60 * energyKWh / effectiveKW`.
