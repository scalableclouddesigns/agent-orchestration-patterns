# Data for Module 05

The lessons read `Supplement_Sales_Weekly.csv` from this folder. The file is not included in the
repo. Place your copy here as `05-CREWAI/DATA/Supplement_Sales_Weekly.csv` (`*.csv` in this
folder is git-ignored).

Expected format: one row per product, platform and week, with these columns:

| Column         | Type                 | Example        | Notes                                         |
| -------------- | -------------------- | -------------- | --------------------------------------------- |
| `Date`         | date (`YYYY-MM-DD`)  | `2020-01-06`   | Week start. Rows are in date order            |
| `Product Name` | text                 | `Whey Protein` | Dropped before modeling                       |
| `Category`     | text                 | `Protein`      | One-hot encoded                               |
| `Units Sold`   | integer              | `161`          | **Target**                                    |
| `Price`        | float                | `31.98`        | A few values are missing; lesson 19 imputes them |
| `Discount`     | float (0–1)          | `0.03`         | A few values are missing                      |
| `Location`     | text                 | `Canada`       | Canada, UK, USA                               |
| `Platform`     | text                 | `Walmart`      | Amazon, Walmart, iHerb                        |

Any weekly sales table with these columns works, so you can also test the lessons on your own data.
