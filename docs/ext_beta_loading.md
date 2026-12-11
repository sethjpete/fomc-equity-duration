# Extension: the market-beta loading of the duration measures

Post-presentation extension (Seth, 2026-12-11, at the professor's request). Locked results
are unchanged. Code: `scripts/21_beta_loading.py` (`make beta`, about 1 minute, needs
`data/processed/chen_ext_D.parquet` from `make durtrade`). Numbers:
`results/tables/ext_beta_loading.md` and `ext_beta_*.csv`. Figures:
`results/figures/ext_beta_1..5_*.png`.

## Bottom line

1. **Chen's duration loads against beta.** Sorting stocks each meeting on their prior-year
   beta, Chen D falls from 59 years (beta 0.54) to 35 (beta 2.0). Across industries it
   correlates -0.56 with beta (95% CI -0.69 to -0.32), across stocks -0.52.
2. **Our plain regression loads long beta.** It rises from 3.8 to 8.1 years across the same
   deciles and correlates +0.83 with beta across industries. By an exact OLS identity,
   b = D_ctrl + g x b_M. The beta channel g x b_M (event beta times the market's 5.2-year
   duration) carries 88% of the regression's cross-industry variance.
3. **With the market's own move as a control, the regression stops loading on beta**
   (corr -0.01) **and turns toward Chen.** Its correlation with Chen flips from -0.29 to
   +0.45 (CI 0.03 to 0.58), and to +0.54 against Chen net of beta. Estimated on separate
   halves of the meetings, so that shared noise cannot inflate it, the correlation is still
   +0.31. The catch is that, outside Gold, little is left after the control: its
   cross-industry reliability is only about 0.1.
4. **Decomposition.** Industry and beta together explain about half of the cross-stock
   variance of Chen D (signal ceiling 63%) and two-thirds of the plain regression's signal.
   Size adds almost nothing to any of the three. The market-controlled measure has little
   stable cross-stock variation to explain (reliability 18%).
5. **Why Chen loads against beta: his denominator uses an unshrunk beta.** Realized betas
   are flatter than prior-year betas: in the FOMC window (slope 0.64) and also on ordinary
   days (0.75). The ratio "return / (beta x market)" therefore makes low-beta stocks look
   long. Replacing beta with the textbook Blume-shrunk beta (0.33 + 0.67 x beta) removes
   the loading: the industry correlation with beta goes from -0.56 to +0.06. This
   Blume-beta Chen D correlates +0.48 with the market-controlled regression.

## 1. Three measures and one identity

For portfolio p and meeting t (162 scheduled meetings 2003-09 to 2023-12, 40-minute TAQ
returns, non-micro stocks ex financials and utilities):

| measure | definition | what it asks |
|---|---|---|
| Chen D | mean over meetings of the VW kept 9.75 r / [beta dER_M + (1 - beta) dRf], dER_M = 0.514 r_M, kept in [1, 300] | how much more p moved than its prior-year beta times the market |
| Regression D (plain), b | -slope of r_p on MPS | how much p moved per unit of surprise |
| Market-controlled regression D, D_ctrl | -coefficient on MPS in r_p = a + c MPS + g r_M | how much p moved per unit of surprise at a given market move |

Here g is the portfolio's event beta. OLS gives exactly **b = D_ctrl + g x b_M**, with
b_M = 5.19 years, the market's own regression duration. The plain regression is therefore a
beta channel plus a rate channel. Chen's measure is close to a beta ratio: with dER_M
proportional to r_M and the small dRf term set aside (dropping it leaves industry Chen D
correlated 0.97 with the original), each stock-meeting is about
19 x r_p / (beta x r_M). Averaged, that tracks 19 x g / beta.

## 2. Chen loads against beta, the regression loads long beta

![beta deciles](../results/figures/ext_beta_1_deciles.png)

| beta decile | 1 | 3 | 5 | 7 | 10 |
|---|---|---|---|---|---|
| prior-year beta | 0.54 | 0.90 | 1.11 | 1.32 | 2.02 |
| event beta g | 0.67 | 0.90 | 1.04 | 1.24 | 1.62 |
| Chen D | 58.6 | 41.1 | 36.0 | 35.9 | 35.2 |
| Chen D, Blume beta | 46.0 | 40.3 | 37.3 | 38.4 | 40.7 |
| regression D | 3.8 | 4.8 | 5.4 | 6.1 | 8.1 |
| controlled D | 0.5 | 0.2 | -0.1 | -0.5 | -0.5 |

![industries](../results/figures/ext_beta_2_industries.png)

Across the FF49 industries, excluding Gold (see the note below):

| correlation with prior-year beta | estimate | 95% CI (bootstrap over meetings) |
|---|---|---|
| Chen D | -0.56 | -0.69 to -0.32 |
| regression D | +0.83 | +0.60 to +0.87 |
| market-controlled regression D | -0.01 | -0.46 to +0.35 |
| Chen D with Blume beta | +0.06 | -0.17 to +0.24 |

These are not artifacts of same-sample noise. With beta measured before the meetings and
each duration estimated on a random half of them, the correlations are -0.52 and +0.77.
In the plain regression, the beta channel g x b_M carries 88% of the cross-industry
variance of b. The rate channel carries 29%, and the covariance between them -16%.

Size is not where the action is. Across size deciles 3-10 Chen D falls from 50 to 43 and
the regression barely moves (5.8 to 5.2). Small stocks have higher betas, so what remains
of size runs through beta (see section 4).

## 3. Net of the market, do the industry rankings look like Chen's?

![agreement](../results/figures/ext_beta_3_agreement.png)

| correlation with Chen D, FF49 ex Gold | same meetings | 95% CI | different halves of the meetings |
|---|---|---|---|
| plain regression D | -0.29 | -0.44 to -0.02 | -0.26 |
| market-controlled regression D | +0.45 | +0.03 to +0.58 | +0.31 (5-95% over splits: 0.22 to 0.41) |
| controlled D vs Chen D net of beta | +0.54 | +0.14 to +0.56 | |
| controlled D vs Chen D with Blume beta | +0.48 | +0.04 to +0.54 | |

Including Gold, controlled vs Chen is +0.64 (+0.54 across halves).

So **yes: net of beta, the regression's industry sort moves toward Chen's.** Under the
control, the top industries are Gold, Household products, Construction, Soda, Chemicals,
Steel and Food. The bottom ones are Books, Aerospace, Autos, Personal services and Guns.
Chen's top five are Gold, Food, Household, Drugs and Soda. The plain regression's top five
are Gold, Construction, Mines, Steel and Coal, which are high-beta cyclicals.

There are two caveats, and they belong next to the result.

- **Not much is left after the control.** Excluding Gold, the controlled D's own split-half
  reliability across industries is about 0.1 (mean split-half correlation 0.06 over 200
  random halves). For the plain regression it is 0.87 and for Chen 0.85. The control removes
  most of the stable cross-industry variation, and what remains is mostly noise. The part
  that is stable is the part that lines up with Chen. A cross-half correlation of 0.31
  against Chen is about what a weak but real common component would produce.
- **Gold dominates.** Its controlled D is 6.8 years; the next industry is under 1.0. Gold
  is the one industry with a large rate exposure beyond its beta (gold rallies on dovish
  surprises while the market's beta channel is small). Including it raises every agreement
  number, so the ex-Gold numbers are the honest ones.

## 4. Variance decomposition: industry, size, market beta

One full-sample estimate per stock: 1,412 stocks with at least 60 meetings and at least 20
kept Chen observations. Each estimate is regressed on modal FF49 industry dummies, modal
NYSE size-decile dummies and beta-decile dummies. The adjusted R2 is split by Shapley
values. The black tick in the figure is the split-half reliability: the share of the
cross-stock variance that is signal at all, which is the most any model could explain.

![decomposition](../results/figures/ext_beta_4_decomposition.png)

| % of cross-stock variance | industry | size | beta | total | signal (reliability) | corr with beta |
|---|---|---|---|---|---|---|
| Chen D | 22 | 4 | 24 | 50 | 63 | -0.52 |
| Regression D (plain) | 12 | 0 | 13 | 25 | 38 | +0.41 |
| Regression D, market-controlled | 7 | 1 | 2 | 10 | 18 | -0.16 |

Out of sample, the groups are fitted on one half of the meetings and scored against each
stock's estimate from the other half. That captures 65% of Chen's signal (beta alone 45%,
industry alone 40%) and 44% of the plain regression's signal (beta alone 63%; the
three-group model fits worse out of sample because its many dummies are estimated with
noise). For the market-controlled measure it captures 20% of a small signal.

How to read this:

- **Chen D is not orthogonal to industry and beta.** Half of its total variance, and most of
  its signal, is industry plus beta. The beta part has the "wrong" sign for a duration (see
  section 5).
- **The plain regression is mostly beta.** Beta alone captures nearly two-thirds of its
  signal, which is the g x b_M channel at stock level.
- **The market-controlled regression is close to orthogonal to all three**, but mainly
  because it is close to pure noise at stock level (reliability 18%). Its small stable part
  is more industry than beta or size.
- **Size is orthogonal to all three** once industry and beta are in the model (0 to 4%).
  The earlier size patterns (Chen's U, the regression's size reversal) came through beta and
  the trim, not through size itself.

## 5. Why

**Chen: a ratio with a beta that is too extreme in the denominator.** Chen D is about
19 x (realized beta) / (prior-year beta). Betas measured over the past year are too
spread out as forecasts. Low ones come in higher and high ones lower: the old
Blume/Vasicek regression to the mean, sharpened here by the selection of extreme
estimates. In our beta deciles:

![mechanism](../results/figures/ext_beta_5_mechanism.png)

- The FOMC-window event beta rises only 0.64 per unit of prior-year beta (0.67 at the
  bottom decile, 1.62 at the top). The ratio 19 g / beta falls from 23.5 to 15.2, which is
  the shape of Chen D across deciles (correlation of the decile means 0.93).
- On **ordinary days with no FOMC news**, the same deciles held for the next 60 trading
  days have daily betas of 0.58 to 1.69 (slope 0.75). That alone takes 19 x beta ratio from
  20.6 to 15.9, **about 57% of the FOMC-window gap**. Over the 60 days before the meeting
  the betas match the prior-year beta (0.53 to 1.87), so the decile construction is
  sound.
- So **most of Chen's negative beta loading is ordinary beta mean reversion and has nothing
  to do with interest rates**. The remainder is a further flattening that appears only in
  the 40-minute FOMC window: high-beta stocks under-react relative to their beta at the
  announcement. It may be genuine, or it may be intraday microstructure (stale prices
  inside 40 minutes); we cannot separate the two with this data.
- Shrinking the denominator beta the textbook way (0.33 + 0.67 x beta) flattens Chen D
  across deciles (46 to 41) and removes the industry correlation with beta (+0.06).
- The [1, 300] trim and the mean of ratios set the level, not the slope. The bottom decile
  keeps 63% of stock-meetings against about 70% elsewhere. Its Chen D (58.6) is about 2.5
  times 19 g / beta, about the same multiple as the top decile (2.3).

**Regression: the market move is in the numerator.** At beta 1 a portfolio inherits the
market's 5.2-year response through g x b_M. Industries differ much more in beta than in
rate exposure beyond beta, so the plain regression sorts mostly on beta: 88% of its
cross-industry variance. This is why it ranks high-beta cyclicals as "long duration".

**After the control.** Removing the market leaves a rate-specific exposure that is small
(within about ±1 year outside Gold), not reliably different across industries outside Gold,
and close to pure noise at stock level. Its stable part agrees with Chen net of beta: staples
and household products above zero, autos, aerospace and publishing below. The two measures
disagreed because each loads on beta, in opposite directions. Remove beta from both and the
same small, defensive-tilted ranking is left.

## What this means for the paper

- The "Chen vs regression" disagreement in the locked results (rank -0.26, beta -0.50 vs
  +0.82) is now explained. It is a beta effect with opposite signs, and the mechanism for
  Chen is mostly ordinary beta mean reversion.
- A beta-clean FOMC duration is small and noisy, apart from Gold. That fits the null
  ledger: sorting on either standard measure is mostly sorting on beta, and once beta is
  removed there is too little stable rate exposure left to trade.
- Possible next step, not done: rerun the main duration-sorted trade on the Blume-beta Chen
  D or on the market-controlled D. Given the reliability numbers above, we expect another
  null.

## Note on the sample

There are 40 FF49 industries with a Chen D on at least 24 meetings (excluding financials and
utilities; Agriculture, Textiles, Fabricated products and Ships have too few kept stocks). Gold has Chen D on only
28 meetings and 10 stocks, and it is an outlier on every measure, so headline numbers
exclude it and the tables also report them with it.
