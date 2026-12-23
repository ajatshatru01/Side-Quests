# Rohu 0.8 classical vs Stockfish 17.1

10 seconds + 100 ms per move. Stockfish used UCI_LimitStrength, one thread, 8 MiB hash. Rohu used FAST_BASELINE. Each opening was played with reversed colors. The referee used python-chess and a 240-ply cap after the opening.

|Stockfish setting|W|D|L|Score|
|---|---|---|---|---|
|1800|12|0|0|100.0%|
|2000|12|0|0|100.0%|
|2200|10|0|2|83.3%|
|2400|7|2|3|66.7%|
|2600|4|2|2|62.5%|
|2800|0|2|6|12.5%|

48.0/64 points. Estimated performance **2565**. Approximate 95% interval from stratified opening-pair resampling: 2466 to 2665.

This fits a single Elo logistic curve to the observed score across the opponent settings. The interval only covers sampling uncertainty, excluding calibration error and clock differences. No conversion to human ratings is implied.

{'CHECKMATE': 58, 'limit': 3, 'INSUFFICIENT_MATERIAL': 2, 'draw': 1}
