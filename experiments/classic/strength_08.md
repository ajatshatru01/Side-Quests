# Rohu 0.8 paired ablations

Each configuration adds the named feature to the 0.7 combined configuration (adaptive LMR, interval and selective Shannon, dynamic graph). The opponent is the preserved 0.7 combined engine unless labeled defaults (adaptive LMR only) or classical (all experimental features disabled). Combined enables all three new options. Clock uses 2000 ms + 30 ms. Depth uses depth 5. Both use the same 32 opening pairs. Low and High are exploratory 95% paired bootstrap Elo bounds, without multiplicity adjustment. The final column is the unadjusted two-sided paired sign-flip p-value.

Measured counts completed Shannon comparisons. Changed counts overrides. Dynamic and Interval count moves with a completed graph or interval comparison. Bounds includes reduced probes and is a subset of Reused. All counts refer to the test side.

|Mode|Arm|W|D|L|Score %|Elo|Low|High|Timeouts|Moves|Measured|Changed|Dynamic|Interval|Reused|Bounds|Sources reused|Graph hits|Tactical signal|Paired p|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|clock|Adaptive|18|30|16|51.6|11|-49|72|0|3885|217|298|1809|217|27368|26248|0|0|0|0.8614|
|clock|Combined|19|26|19|50.0|0|-66|60|0|3947|203|495|2451|203|32056|30746|243714|33382|1469|1.0|
|clock|Combined vs classical|9|16|39|26.6|-177|-255|-106|0|3973|250|415|2452|250|42165|40542|235454|30278|1462|0.0|
|clock|Combined vs defaults|19|21|24|46.1|-27|-95|38|0|3952|240|479|2389|240|35253|33724|216940|30414|1454|0.5164|
|clock|Incremental|21|16|27|45.3|-33|-112|49|0|3948|167|290|1682|167|20830|19939|150732|17087|0|0.5005|
|clock|Tactics|22|21|21|50.8|5|-66|77|0|4015|192|479|2449|192|28927|27652|0|0|1475|1.0|
|depth|Adaptive|24|19|21|52.3|16|-22|60|0|3710|175|213|1659|175|19217|18398|0|0|0|0.6172|
|depth|Combined|24|17|23|50.8|5|-72|77|0|3766|231|422|2328|231|38429|36723|247393|20303|1437|1.0|
|depth|Combined vs classical|25|19|20|53.9|27|-49|106|0|3916|252|422|2480|252|40899|39262|230524|20963|1457|0.5795|
|depth|Combined vs defaults|26|24|14|59.4|66|0|137|0|3840|280|416|2401|280|46210|44194|231326|20660|1406|0.0965|
|depth|Incremental|24|16|24|50.0|0|0|0|0|3641|130|195|1607|130|14195|13586|114427|8165|0|1.0|
|depth|Tactics|24|17|23|50.8|5|-72|77|0|3774|178|424|2330|178|28979|27679|0|0|1436|1.0|

## Opening sensitivity

Score percentages for the original 16 and the additional 16 lines. These are descriptive subsets of the same matches.

|Mode|Arm|Original %|Additional %|
|---|---|---|---|
|clock|Adaptive|50.00|53.12|
|clock|Combined|53.12|46.88|
|clock|Combined vs classical|34.38|18.75|
|clock|Combined vs defaults|56.25|35.94|
|clock|Incremental|53.12|37.50|
|clock|Tactics|54.69|46.88|
|depth|Adaptive|53.12|51.56|
|depth|Combined|43.75|57.81|
|depth|Combined vs classical|50.00|57.81|
|depth|Combined vs defaults|65.62|53.12|
|depth|Incremental|50.00|50.00|
|depth|Tactics|43.75|57.81|
