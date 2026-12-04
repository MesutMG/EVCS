# EV charging station simulation

IE3081 project comparing a shared FIFO station with 4 AC and 2 DC chargers against separate AC/DC FIFO queues with 2 AC and 4 DC chargers.

| Deliverable | File |
| --- | --- |
| 72-hour AnyLogic comparison | [EVCS_Study.alp](EVCS_Study.alp) |
| Road-traffic demonstration with 2D and 3D views | [EVCS.alp](EVCS.alp) |
| Final project report | [EVCS-Final-Report.pdf](output/pdf/EVCS-Final-Report.pdf) |
| Paired results and statistical intervals | [Raw replications](results/replications.csv) · [Statistics](results/statistics.csv) · [Sensitivity](results/sensitivity.csv) |
| Input data and modeling assumptions | [Input distributions](Input%20distributions.md) |

## Run the project

Open `EVCS_Study.alp` in AnyLogic 8.9.10 and run **Simulation**. The dashboard displays both designs for the same demand seed. The console prints one CSV row per design at hour 72. The experiment exposes the seed, total waiting capacity, and AC/DC rated power.

Open `EVCS.alp` to show the road layout, vehicle movement, parking, balking, and reneging in 2D or 3D. It is a short demonstration for the Road Traffic Library in AnyLogic Personal Learning Edition. The 72-hour comparison models arrivals at the station and abstracts away highway traffic, driving, and parking maneuvers.

## Reproduce the study

Run these commands from the repository root with JDK 17 or newer and Python 3. The report builder also needs ReportLab and Arial fonts on Windows.

```powershell
java study/StationStudy.java 50 10 9 15 > results/replications.csv
java study/StationStudy.java 50 0 9 15 > results/queue-0.csv
java study/StationStudy.java 50 5 9 15 > results/queue-5.csv
java study/StationStudy.java 50 15 9 15 > results/queue-15.csv
java study/StationStudy.java 50 10 9 30 > results/dc-30.csv
python -B study/analyze.py
python -B study/build_report.py
```

The four Java arguments are paired replications, waiting spaces, AC kW, and DC kW. Both designs reuse each seed's EV arrivals and attributes. To regenerate the AnyLogic study after editing the shared Java source, run `python -B study/build_anylogic.py`.

Run the station logic checks with:

```powershell
$testOutput = Join-Path ([IO.Path]::GetTempPath()) 'evcs-study-classes'
New-Item -ItemType Directory -Force -Path $testOutput | Out-Null
javac -d $testOutput study/StationStudy.java study/StationStudyCheck.java
java -cp $testOutput StationStudyCheck
```

## GitHub issue coverage

| Issues | Evidence |
| --- | --- |
| [#15](https://github.com/MesutMG/EVCS/issues/15), [#16](https://github.com/MesutMG/EVCS/issues/16), [#17](https://github.com/MesutMG/EVCS/issues/17) | 50 paired 72-hour runs, 95% confidence and prediction intervals, paired differences, and per-output run-count projections. |
| [#22](https://github.com/MesutMG/EVCS/issues/22), [#23](https://github.com/MesutMG/EVCS/issues/23), [#24](https://github.com/MesutMG/EVCS/issues/24) | Both designs run from the same event logic and use identical output definitions. The study has two independently dispatched FIFO lanes in the Alternative. |
| [#25](https://github.com/MesutMG/EVCS/issues/25), [#26](https://github.com/MesutMG/EVCS/issues/26), [#28](https://github.com/MesutMG/EVCS/issues/28), [#29](https://github.com/MesutMG/EVCS/issues/29) | The final report combines the supplied conceptual model with implemented logic, inputs, visual views, experiment results, and uncertainty. |
