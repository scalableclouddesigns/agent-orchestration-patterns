"""Lesson 19: the manual machine learning baseline (no agents, no LLM calls).

Predicts weekly 'Units Sold' for a supplement retailer, step by step, by hand:
  1. Load and inspect the data
  2. Impute missing Price/Discount values (median)
  3. Exploratory data analysis (plots)
  4. One-hot encode, select features, 80/20 time-ordered split
  5. Linear Regression, then Random Forest, then compare
  6. Random Forest feature importances
  7. Practice solutions: mean imputation vs dropping rows, a 70/30 shuffled split, XGBoost
Lesson 20 hands these same steps to a CrewAI crew, so this script is the reference result.

The dataset is not in the repo. Put Supplement_Sales_Weekly.csv in 05-CREWAI/DATA/
(see 05-CREWAI/DATA/README.md for the expected columns).

Install with: pip install -r 05-CREWAI/requirements.txt (separate venv, see the module README)
No API keys needed.

Run from the repo root:
    python 05-CREWAI/19-ML-BASELINE/ml_baseline.py              # everything, with plots
    python 05-CREWAI/19-ML-BASELINE/ml_baseline.py --no-plots   # metrics only
"""

import sys
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

DATA_PATH = Path(__file__).resolve().parent.parent / "DATA" / "Supplement_Sales_Weekly.csv"
SHOW_PLOTS = "--no-plots" not in sys.argv

sns.set(style="whitegrid")  # Set a nice default style for seaborn plots
plt.rcParams["figure.figsize"] = (12, 6)  # Set default figure size for matplotlib plots
warnings.filterwarnings("ignore")  # Ignore general warnings for cleaner output


def show():
    """Show the current figure, or close it when running with --no-plots."""
    if SHOW_PLOTS:
        plt.show()
    else:
        plt.close()


def regression_metrics(y_true, y_pred):
    """Return MAE, MSE, RMSE and R² for a set of predictions."""
    mse = mean_squared_error(y_true, y_pred)
    return mean_absolute_error(y_true, y_pred), mse, np.sqrt(mse), r2_score(y_true, y_pred)


def print_metrics(name, metrics):
    mae, mse, rmse, r2 = metrics
    print(f"\nEvaluating {name}:")
    print(f"  Mean Absolute Error (MAE): {mae:.2f}")
    print(f"  Mean Squared Error (MSE): {mse:.2f}")
    print(f"  Root Mean Squared Error (RMSE): {rmse:.2f}")
    print(f"  R-squared (R²): {r2:.4f}")


if not DATA_PATH.exists():
    sys.exit(f"Dataset not found at {DATA_PATH}. See 05-CREWAI/DATA/README.md.")

# --- 1. Load and inspect -----------------------------------------------------------------
df = pd.read_csv(DATA_PATH)
print(f"Dataset loaded successfully from {DATA_PATH.name}")
print(f"Dataset shape: {df.shape[0]} rows, {df.shape[1]} columns")

print("\nFirst 5 rows of the dataset:")
print(df.head())
print("\nDataset Information:")
df.info()
print("\nDescriptive Statistics (Numerical Columns):")
print(df.describe())
print("\nDescriptive Statistics (Categorical Columns):")
print(df.describe(include=["object"]))
print("\nInitial check for missing values:")
print(df.isnull().sum())

# --- 2. Handle missing values (median imputation) ----------------------------------------
# The course imputes on the whole DataFrame before splitting, for teaching simplicity.
# A more rigorous approach splits first and fits the imputer on the training data only.
print("\nHandling missing values using Median Imputation...")
cols_with_missing = ["Price", "Discount"]
median_imputer = SimpleImputer(strategy="median")
df[cols_with_missing] = median_imputer.fit_transform(df[cols_with_missing])

print("\nMissing values after Median Imputation:")
print(df.isnull().sum())

# --- 3. Exploratory data analysis --------------------------------------------------------
# Distribution of the target. If skewness is high (> 1 or < -1), consider a log transform.
plt.figure(figsize=(10, 5))
sns.histplot(df["Units Sold"], kde=True, bins=30)
plt.title("Distribution of Units Sold")
plt.xlabel("Units Sold")
plt.ylabel("Frequency")
show()
print(f"Units Sold Skewness: {df['Units Sold'].skew():.2f}")

# Numerical features: histogram and box plot for each
for col in ["Price", "Discount"]:
    plt.figure(figsize=(10, 4))
    sns.histplot(df[col], kde=True, bins=25)
    plt.title(f"Distribution of {col}")
    show()

    plt.figure(figsize=(10, 2))
    sns.boxplot(x=df[col])
    plt.title(f"Box Plot of {col}")
    show()

# Categorical features: frequency of each value
categorical_features = ["Category", "Location", "Platform"]
for col in categorical_features:
    plt.figure(figsize=(12, 5))
    sns.countplot(y=df[col], order=df[col].value_counts().index, palette="viridis")
    plt.title(f"Frequency of each {col}")
    plt.xlabel("Count")
    plt.ylabel(col)
    show()

# Numerical features vs the target
for col in ["Price", "Discount"]:
    plt.figure(figsize=(8, 5))
    sns.scatterplot(x=df[col], y=df["Units Sold"], alpha=0.5)
    plt.title(f"{col} vs Units Sold")
    show()

# Correlation heatmap (numeric columns only)
numeric_df = df.select_dtypes(include=np.number)
plt.figure(figsize=(10, 7))
sns.heatmap(numeric_df.corr(), annot=True, cmap="coolwarm", fmt=".2f", linewidths=0.5)
plt.title("Correlation Matrix")
show()

# Categorical features vs the target, ordered by median units sold
for col in categorical_features:
    plt.figure(figsize=(14, 6))
    order = df.groupby(col)["Units Sold"].median().sort_values(ascending=False).index
    sns.boxplot(y=col, x="Units Sold", data=df, order=order, palette="Spectral")
    plt.title(f"Units Sold Distribution by {col}")
    show()

# --- 4. Preprocessing --------------------------------------------------------------------
# One-hot encoding. drop_first=True avoids perfectly collinear dummy columns.
print("\nPerforming One-Hot Encoding on categorical features...")
df_processed = pd.get_dummies(df.copy(), columns=categorical_features, drop_first=True)
print("Shape before encoding:", df.shape)
print("Shape after encoding:", df_processed.shape)
print("Columns added:", list(set(df_processed.columns) - set(df.columns)))

# Features and target. 'Product Name' is too specific and 'Date' is not used as a feature.
y = df_processed["Units Sold"]
X = df_processed.drop(columns=["Product Name", "Date", "Units Sold"])
print("\nTarget variable 'y' shape:", y.shape)
print("Features 'X' shape:", X.shape)
print("Features being used for modeling:", X.columns.tolist())

# 80/20 split without shuffling, so the test set is the most recent weeks
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
print("\nTraining set shape (X_train):", X_train.shape)
print("Testing set shape (X_test):", X_test.shape)

# --- 5. Linear Regression vs Random Forest -----------------------------------------------
linear_model = LinearRegression()
linear_model.fit(X_train, y_train)
y_pred_linear = linear_model.predict(X_test)
mae_linear, mse_linear, rmse_linear, r2_linear = regression_metrics(y_test, y_pred_linear)
print_metrics("Linear Regression Model", (mae_linear, mse_linear, rmse_linear, r2_linear))

plt.figure(figsize=(8, 8))
plt.scatter(y_test, y_pred_linear, alpha=0.5)
plt.xlabel("Actual Units Sold")
plt.ylabel("Predicted Units Sold")
plt.title("Linear Regression: Actual vs. Predicted Units Sold")
plt.grid(True)
show()

rf_model = RandomForestRegressor(random_state=42)
rf_model.fit(X_train, y_train)
y_pred_rf = rf_model.predict(X_test)
mae_rf, mse_rf, rmse_rf, r2_rf = regression_metrics(y_test, y_pred_rf)
print_metrics("Random Forest Model", (mae_rf, mse_rf, rmse_rf, r2_rf))

print("\n--- Comparison ---")
print(f"Linear Regression R²: {r2_linear:.4f}")
print(f"Random Forest R²:     {r2_rf:.4f} (Test Set)")
print(f"Linear Regression RMSE: {rmse_linear:.2f}")
print(f"Random Forest RMSE:     {rmse_rf:.2f}")

plt.figure(figsize=(8, 8))
plt.scatter(y_test, y_pred_rf, alpha=0.5)
plt.xlabel("Actual Units Sold")
plt.ylabel("Predicted Units Sold")
plt.title("Random Forest: Actual vs. Predicted Units Sold")
plt.grid(True)
show()

# --- 6. Feature importance ---------------------------------------------------------------
sorted_importances = pd.Series(rf_model.feature_importances_, index=X_train.columns).sort_values(ascending=False)
print("\nTop 10 Most Important Features:")
print(sorted_importances.head(10))

num_features_to_plot = min(20, len(sorted_importances))
plt.figure(figsize=(12, 8))
sns.barplot(
    x=sorted_importances.head(num_features_to_plot),
    y=sorted_importances.head(num_features_to_plot).index,
    palette="mako",
)
plt.xlabel("Feature Importance Score")
plt.ylabel("Features")
plt.title(f"Top {num_features_to_plot} Feature Importances (Random Forest)")
show()

# --- 7. Practice solutions ---------------------------------------------------------------
print("\n=== Practice: data exploration ===")
print(df.tail(7))
print("Locations:", df["Location"].unique())
print("Platforms:", df["Platform"].unique())
print("Unique products:", df["Product Name"].nunique())

numeric_df = df.select_dtypes(include="number")
units_corr = numeric_df.corr()["Units Sold"].drop("Units Sold")
print(f"Highest positive correlation with units sold: {units_corr.idxmax()} ({units_corr.max():.2f})")
print(df.groupby("Platform")["Units Sold"].median().sort_values(ascending=False))

print("\n=== Practice: mean imputation vs dropping rows ===")
df_practice_opportunity = pd.read_csv(DATA_PATH)
mean_imputer = SimpleImputer(strategy="mean")
df_practice_opportunity[["Price", "Discount"]] = mean_imputer.fit_transform(
    df_practice_opportunity[["Price", "Discount"]]
)
print(df_practice_opportunity.isnull().sum())

df_practice_opportunity = pd.read_csv(DATA_PATH)
print(f"Rows before dropping: {df_practice_opportunity.shape[0]}")
df_practice_opportunity = df_practice_opportunity.dropna(subset=["Price", "Discount"])
print(f"Rows after dropping: {df_practice_opportunity.shape[0]}")

print("\n=== Practice: Linear Regression R² interpretation ===")
if r2_linear > 0.9:
    print("Excellent explanatory power.")
elif r2_linear > 0.7:
    print("Good fit.")
else:
    print("Model may be under-fitting; consider non-linear models.")

print("\n=== Practice: XGBoost on the original 80/20 split ===")
xgb_model = xgb.XGBRegressor(random_state=42)
xgb_model.fit(X_train, y_train)
mae_xgb, mse_xgb, rmse_xgb, r2_xgb = regression_metrics(y_test, xgb_model.predict(X_test))
print_metrics("XGBoost Model", (mae_xgb, mse_xgb, rmse_xgb, r2_xgb))

r2_scores = {"Linear Regression": r2_linear, "Random Forest": r2_rf, "XGBoost": r2_xgb}
rmse_scores = {"Linear Regression": rmse_linear, "Random Forest": rmse_rf, "XGBoost": rmse_xgb}
print(f"Best model based on R²: {max(r2_scores, key=r2_scores.get)}")
print(f"Best model based on RMSE: {min(rmse_scores, key=rmse_scores.get)}")

# The practice question asks for a 75/25 split; the course solution uses 70/30 with shuffling.
# Kept as in the course. No random_state, so results vary slightly between runs.
print("\n=== Practice: retrain all three models on a shuffled 70/30 split ===")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, shuffle=True)
print(f"Rows add up: {X_train.shape[0] + X_test.shape[0] == df.shape[0]}")

models = {
    "Linear Regression": LinearRegression(),
    "Random Forest": RandomForestRegressor(random_state=42),
    "XGBoost": xgb.XGBRegressor(n_estimators=100, learning_rate=0.1, max_depth=6, random_state=42, n_jobs=-1),
}
for name, model in models.items():
    model.fit(X_train, y_train)
    _, _, rmse, r2 = regression_metrics(y_test, model.predict(X_test))
    print(f"{name:<18} R²: {r2:.4f}   RMSE: {rmse:.2f}")
