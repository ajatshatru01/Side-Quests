# The value of thinking before search

## Three questions that can disagree

1. **Uncertainty**. Are many moves plausible, or do value estimators disagree?
2. **Benefit**. If we spend more nodes, how much better will the chosen move be?
3. **Decision**. Is that expected benefit worth more than the time, inference cost and opportunities we give up?

A forced recapture can be obvious and cheap. A quiet position with six equivalent plans can have high policy entropy and almost no benefit from deeper search. A plausible move with a hidden refutation can have low entropy and a large benefit. These examples motivate measuring the second question directly.

## Define the intervention

Let $s$ contain the board and legally relevant history, $h$ the search state including caches, $B$ the starting budget, and $\delta$ the extra budget. Write $a_b=A(s,h,b)$ for the move returned by a specified algorithm at budget $b$. Let $Q_R(s,a)$ denote utility according to a separate evaluator $R$. Define

$$
Y_{B,\delta}=Q_R(s,a_{B+\delta})-Q_R(s,a_B), \qquad
g(x,B,\delta)=\mathbb E[Y_{B,\delta}\mid X(s)=x,B,\delta].
$$

The pre-search features $X$ must be available without running either candidate search. Offline labels may use both. A negative observation means more search led to a worse move under the reference. When the choice stays the same, $Y=0$, even if the engine revises its evaluation. A perfect decision maker could ignore extra information. A finite heuristic search can change its mind in the wrong direction.

G7 estimates $g$ for $\delta=B$. Its reference utility is $50\tanh(\mathrm{cp}/400)$ with signed mate mapped to 10,000 cp in magnitude. The teacher searches each differing candidate at a fixed effort. Saturation discounts further advantages in decisive positions. Teacher mistakes, horizon effects and the utility scale affect the target. This is a model of a particular search procedure under a particular judge.

A useful decomposition, exact for this label, is

$$
g=P(a_{B+\delta}\ne a_B\mid x,B,\delta)\,
\mathbb E[Y\mid a_{B+\delta}\ne a_B,x,B,\delta].
$$

When the change probability is zero, define the product as zero. Predicting only the first factor rewards instability, including harmful switches. G7 compared direct regression with blends that pooled the conditional mean. Validation selected direct regression. A new study could let both factors vary with the board.

## Why ranking can work with low predictive accuracy

For a fixed set of decisions, let $a$ indicate who receives extra search. With the same number of allocations and identical extra cost per decision, the advantage over uniform allocation is

$$
\mathbb E[aY]-\mathbb E[a]\mathbb E[Y]=\mathrm{Cov}(a,Y).
$$

This identity explains why predicting noisy individual gains with small improvements in mean squared error can still help budget assignment. It also explains why assigning more effort to high-entropy decisions helps only when that choice covaries with **signed improvement**. Positive correlation with a move change alone is insufficient. [Study 01](studies/01-presearch/README.md) computes this covariance within opening groups.

With equal costs, known expected gains and exactly $k$ extensions, sorting by $g$ is optimal in expectation. Exchanging a selected lower-gain board for a higher-gain unselected one cannot reduce total expected utility. Independence is unnecessary for this additive objective. Variable costs and interactions between decisions invalidate that simple rule.

## From a score to a clock decision

An online player cannot sort future boards. For a simple cost-sensitive decision, let $c$ measure incremental milliseconds, including any additional inference, and let $\lambda$ measure expected utility lost elsewhere per millisecond. An approximate rule is

$$
\text{extend when } \widehat g(x,B,\delta) > \lambda\,\mathbb E[c\mid x,B,\delta].
$$

If the predictor runs on every board, its fixed cost must also be charged when comparing whole policies. A fixed threshold is a proxy for a constant opportunity cost. Under a chess clock, remaining time, increment, game phase and flag risk change that cost. An exact sequential model would account for the effect of a move on later positions and the future clock. Greedy thresholds need not maximize game score.

The current [G7 controller](../engines/g7/main.cpp) standardizes the prediction within a budget bucket and scales time between 0.55 and 1.75 times the base allowance. It approximates nodes from time. It does not solve the sequential optimization above. A prediction about doubling from 5,000 to 10,000 nodes need not describe the marginal return from 100,000 to 105,000.

## What the neural system supplies

Each square has 22 inputs. Two residual layers aggregate 48-dimensional representations separately over four directed relations. Learned weights depend on relation and endpoint types. The [encoder](../engines/g5/g4.cpp) and [readout](../engines/g6/readout.hpp) produce move and board representations. A tactically adjusted legal-move distribution $p$ gives

$$
H=-\sum_m p_m\log_2(p_m)/\log_2|A(s)|
$$

for at least two legal moves. For four value outputs $v_j$, set $p_j=(1+v_j)/2$. The ensemble disagreement statistic is $H_b(\bar p)-\frac14\sum_j H_b(p_j)$, where $H_b$ is binary entropy. This is a Jensen gap over value heads. It does not measure the information a future search will actually reveal.

[Root inference](../engines/g6/search.cpp) supplies features to the [60-tree regression model](../engines/g7/fit.py). The move policy also affects eligible root ordering. Classical alpha-beta evaluates leaves. Disabling clock modulation leaves ordering active, and withholding explicit entropy still leaves correlated graph outputs. These distinctions determine which causal claims a control can support.

[Research index](README.md) | [Literature](literature.md) | [Next experiment](protocols/02-clock.md)
