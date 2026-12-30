# Data: California Proposition 99

`california_prop99.csv` - per-capita cigarette sales (packs) for 39 US states, 1970-2000, semicolon
separated. Columns: `State`, `Year`, `PacksPerCapita`, `treated` (1 for California from 1989).

Original study: Abadie, A., Diamond, A. & Hainmueller, J. (2010). *Synthetic Control Methods for
Comparative Case Studies: Estimating the Effect of California's Tobacco Control Program.* Journal of
the American Statistical Association, 105(490), 493-505.

This copy was downloaded from the `synthdid` research repository
(https://github.com/synth-inference/synthdid, `data/california_prop99.csv`). Checked on download:
1,209 rows = 39 states x 31 years, no missing values or duplicate state-years, California treated
1989-2000 only. It is published research data; please cite the paper above if you reuse it.

---

# Data: West German reunification

`west_germany_reunification.csv` - GDP per capita (PPP, USD) and a few other indicators for West
Germany and 16 other OECD countries, 1960-2003. Columns include `country`, `year`, `gdp`. West
Germany is the treated unit; reunification took place in 1990.

Original study: Abadie, A., Diamond, A. & Hainmueller, J. (2015). *Comparative Politics and the
Synthetic Control Method.* American Journal of Political Science, 59(2), 495-510.

Downloaded from the `SyntheticControlMethods` repository
(https://github.com/OscarEngelbrektson/SyntheticControlMethods, `examples/datasets/german_reunification.csv`).
Checked on download: 748 rows = 17 countries x 44 years, no missing `gdp`, no duplicate country-years.
Published research data; please cite the paper above if you reuse it.
