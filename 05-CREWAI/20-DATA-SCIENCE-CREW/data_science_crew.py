"""Lesson 20: a CrewAI crew that automates the lesson 19 regression analysis.

Three role-based agents run three tasks in a sequential process:
  planner (no tools)  ->  analyst/preprocessor (code tool)  ->  modeler/evaluator (code tool)
The two worker agents write Python and run it with NotebookCodeExecutor, which executes the code
in this script's global namespace. That is how shared_df, X_train and trained_model pass between
agents: through shared Python state, not through the LLM context.

Demos, in order:
  1. Test the tool directly (add_numbers, plus the combine_string practice solution)
  2. The course crew: Random Forest, with metrics and top 10 feature importances
  3. Practice solution: the same crew comparing a Decision Tree with a Random Forest

SECURITY WARNING: the agents' code runs with exec() in this process and may pip install
packages. See notebook_executor.py and the module README before running.

The dataset is not in the repo. Put Supplement_Sales_Weekly.csv in 05-CREWAI/DATA/
(see 05-CREWAI/DATA/README.md for the expected columns).

Install with: pip install -r 05-CREWAI/requirements.txt (separate venv, see the module README)
Requires OPENAI_API_KEY in .env. Each crew run makes a few dozen LLM calls.

Run from the repo root:
    python 05-CREWAI/20-DATA-SCIENCE-CREW/data_science_crew.py              # all demos
    python 05-CREWAI/20-DATA-SCIENCE-CREW/data_science_crew.py --base-only  # demos 1-2 only
"""

import os
import sys
from pathlib import Path

import pandas as pd
from crewai import LLM, Agent, Crew, Process, Task
from dotenv import load_dotenv

from notebook_executor import NotebookCodeExecutor

LESSON_DIR = Path(__file__).resolve().parent
DATA_PATH = LESSON_DIR.parent / "DATA" / "Supplement_Sales_Weekly.csv"
LOG_FILE = str(LESSON_DIR / "crew_log.txt")  # course: output_log_file=True (logs.txt in the working directory)

load_dotenv()
os.environ["OPENAI_API_KEY"]  # fails fast if the key is missing

# The course passed langchain_openai.ChatOpenAI(model="gpt-4.1-mini-2025-04-14").
# CrewAI 1.x rejects LangChain model objects, so this uses CrewAI's own LLM class.
# gpt-4.1-mini-2025-04-14 shuts down on 14 Jan 2027; gpt-6-luna is OpenAI's listed replacement.
llm = LLM(model="gpt-6-luna")

if not DATA_PATH.exists():
    sys.exit(f"Dataset not found at {DATA_PATH}. See 05-CREWAI/DATA/README.md.")

# The data the agents work on: a global DataFrame the tool's namespace can see
shared_df = pd.read_csv(DATA_PATH)

# The tool executes code in this module's globals, so agents can read and create variables here
notebook_executor_tool = NotebookCodeExecutor(namespace=globals())


# --- 1. Test the tool directly -----------------------------------------------------------
def add_numbers(a, b):
    return a + b


def combine_string(str1, str2):
    """Practice solution: join two strings with an underscore."""
    return str1 + "_" + str2


print("Testing tool:\n")
print(notebook_executor_tool.run(code="print(add_numbers(1,2))"))
print(notebook_executor_tool.run(code="print(combine_string('llm','engineering'))"))


# --- 2. The course crew ------------------------------------------------------------------
def build_regression_crew() -> Crew:
    # The planner writes the plan; it has no tools and cannot delegate
    planner_agent = Agent(
        role="Lead Data Scientist and Planner",
        goal=(
            "Analyze the objective (predict 'Units Sold') assuming data is in a global pandas DataFrame 'shared_df'. "
            "Create a step-by-step plan for regression analysis. Instruct subsequent agents on the GOALS for each step."
            "(e.g., inspect data, preprocess, model, evaluate) and tell them to use the 'Notebook Code Executor' tool "
            "to WRITE and EXECUTE the necessary Python code."
        ),
        backstory="Experienced data scientist planning ML projects. Knows data is in 'shared_df' and agents will write and execute code using a tool.",
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    # Writes and runs pandas/sklearn code that leaves X_train, X_test, y_train, y_test in globals
    analyst_preprocessor_agent = Agent(
        role="Data Analysis and Preprocessing Expert",
        goal=(
            "Follow the plan for data analysis and preprocessing. **Write the necessary Python code** using pandas and scikit-learn "
            "to operate on the global pandas DataFrame 'shared_df'. Your code must perform inspection (shape, info, nulls, describe), "
            "handle date/identifiers (convert 'Date', sort, drop 'Date'/'Product Name'), encode categoricals (OneHotEncode 'Platform' modifying 'shared_df'), "
            "and finally **create the global variables X_train, X_test, y_train, y_test** from 'shared_df' using an 80/20 split (shuffle=False). "
            "Use the 'Notebook Code Executor' tool to execute the code you write. Ensure your generated code includes print statements for key results."
        ),
        backstory=(
            "Meticulous analyst skilled in writing pandas/sklearn code. Uses the 'Notebook Code Executor' tool to run the generated code. "
            "Knows data is in global 'shared_df' and must create global train/test variables."
        ),
        llm=llm,
        tools=[notebook_executor_tool],
        allow_delegation=False,
        verbose=True,
    )

    # Trains and evaluates on the variables the analyst left in globals
    modeler_evaluator_agent = Agent(
        role="Machine Learning Modeler and Evaluator",
        goal=(
            "Follow the plan for modeling and evaluation. **Write the necessary Python code** using scikit-learn. "
            "Assume global variables X_train, X_test, y_train, y_test exist. Your code must train a RandomForestRegressor(random_state=42), "
            "make predictions on X_test, calculate and print evaluation metrics (MAE, MSE, RMSE, R²), and print the top 10 feature importances. "
            "Use the 'Notebook Code Executor' tool to execute the code you write. "
            "Finally, include the exact Python code you generated and executed in your final response, formatted in a markdown block."
        ),
        backstory=(
            "ML engineer specialized in regression. Writes scikit-learn code and uses the 'Notebook Code Executor' tool to run it. "
            "Expects global train/test split variables (X_train etc.) to be available."
        ),
        llm=llm,
        tools=[notebook_executor_tool],
        allow_delegation=False,
        verbose=True,
    )

    planning_task = Task(
        description=(
            "1. Goal: Create a plan for regression predicting 'Units Sold'.\n"
            "2. Data Context: Global pandas DataFrame 'shared_df' is available.\n"
            "3. Plan Steps: Outline sequence, instructing agents on their GOALS for each step and to use the 'Notebook Code Executor' tool to WRITE and RUN Python code:\n"
            "    a. Goal: Inspect global 'shared_df' (shape, info, nulls, describe).\n"
            "    b. Goal: Preprocess global 'shared_df' (handle Date [to_datetime, sort, drop], drop identifiers ['Product Name'], OneHotEncode 'Platform' [update 'shared_df'], create global X/y vars, create global train/test split vars X_train/test, y_train/test [80/20, shuffle=False]).\n"
            "    c. Goal: Train RandomForestRegressor using global X_train, y_train (use random_state=42).\n"
            "    d. Goal: Evaluate model on global X_test (predict, calc & print MAE, MSE, RMSE, R2).\n"
            "    e. Goal: Extract & print top 10 feature importances from the trained model.\n"
            "5. Output: Numbered plan focusing on the objectives for each data science step."
        ),
        expected_output=(
            "Numbered plan outlining the data science goals for subsequent agents, reminding them to generate code and use the 'Notebook Code Executor' tool, interacting with global variables like 'shared_df' and 'X_train'."
        ),
        agent=planner_agent,
    )

    data_analysis_preprocessing_task = Task(
        description=(
            "Follow the analysis/preprocessing plan. Your goal is to inspect and prepare the global 'shared_df' DataFrame and create global training/testing variables. "
            "You MUST **generate Python code** to achieve this and then execute it using the 'Notebook Code Executor' tool. "
            "Specifically, your generated code needs to:\n"
            "1. Inspect the 'shared_df' DataFrame (print shape, info(), isnull().sum(), describe()).\n"
            "2. Convert 'Date' column in 'shared_df' to datetime objects, sort 'shared_df' by 'Date', then drop the 'Date' and 'Product Name' columns from 'shared_df'.\n"
            "3. One-Hot Encode the 'Platform' column in 'shared_df' (use pd.get_dummies, drop_first=True). **Crucially, ensure 'shared_df' DataFrame variable is updated with the result of the encoding.**\n"
            "4. Create a global variable 'y' containing the 'Units Sold' column from 'shared_df'.\n"
            "5. Create a global variable 'X' containing the remaining columns from the updated 'shared_df' (after dropping 'Units Sold').\n"
            "6. Split 'X' and 'y' into global variables: 'X_train', 'X_test', 'y_train', 'y_test' using an 80/20 split with `shuffle=False`. Ensure these four variables are created in the global scope.\n"
            "Make sure your generated code includes necessary imports (like pandas, train_test_split) and print statements for verification (e.g., printing shapes of created variables like X_train.shape)."
        ),
        expected_output=(
            "Output from the 'Notebook Code Executor' tool showing the successful execution of agent-generated code. This includes printouts confirming:\n"
            "- Initial data inspection results for 'shared_df'.\n"
            "- Confirmation of DataFrame modifications (e.g., shape after encoding).\n"
            "- Confirmation of the creation and shapes of global variables X, y, X_train, X_test, y_train, y_test."
        ),
        agent=analyst_preprocessor_agent,
        tools=[notebook_executor_tool],
    )

    modeling_evaluation_task = Task(
        description=(
            "Follow the modeling/evaluation plan. Your goal is to train a model, evaluate it, and report results. "
            "You MUST **generate Python code** assuming global variables X_train, X_test, y_train, y_test exist, and execute it using the 'Notebook Code Executor' tool. "
            "Specifically, your generated code needs to:\n"
            "1. Train a `RandomForestRegressor` model (use `random_state=42`) using the global `X_train` and `y_train` variables. Store the trained model in a global variable named `trained_model`.\n"
            "2. Make predictions on the global `X_test` variable.\n"
            "3. Calculate and print the MAE, MSE, RMSE, and R-squared metrics by comparing predictions against the global `y_test` variable.\n"
            "4. Calculate and print the top 10 feature importances from the trained model (using `X_train.columns` for feature names).\n"
            "Make sure your generated code includes necessary imports (like RandomForestRegressor, metrics functions from sklearn.metrics, numpy, pandas) and print statements for all results.\n"
            "Finally, include the exact Python code you generated and executed within a markdown code block (```python...```) in your final response."
        ),
        expected_output=(
            "Output from the 'Notebook Code Executor' tool showing the successful execution of agent-generated code, including:\n"
            "- Printed regression metrics (MAE, MSE, RMSE, R²).\n"
            "- Printed top 10 feature importances.\n"
            "The final response MUST also contain a markdown code block (```python...```) showing the exact Python code that was generated and executed for these steps."
        ),
        agent=modeler_evaluator_agent,
        tools=[notebook_executor_tool],
    )

    # Sequential process: each task runs in list order and sees the earlier tasks' outputs
    return Crew(
        agents=[planner_agent, analyst_preprocessor_agent, modeler_evaluator_agent],
        tasks=[planning_task, data_analysis_preprocessing_task, modeling_evaluation_task],
        process=Process.sequential,
        verbose=True,  # show agent reasoning and tool calls
        output_log_file=LOG_FILE,
    )


# --- 3. Practice solution: Decision Tree vs Random Forest --------------------------------
def build_comparison_crew() -> Crew:
    planner_agent = Agent(
        role="Lead Data Scientist and Planner",
        goal=(
            "Analyze the objective (predict 'Units Sold') assuming data is in a global pandas DataFrame 'shared_df'. "
            "Create a step-by-step plan for regression analysis. Instruct subsequent agents on the GOALS for each step "
            "(e.g., inspect data, preprocess, model, evaluate) and tell them to use the 'Notebook Code Executor' tool "
            "to WRITE and EXECUTE the necessary Python code."
        ),
        backstory="Experienced data scientist planning ML projects. Knows data is in 'shared_df' and agents will write and execute code using a tool.",
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    analyst_preprocessor_agent = Agent(
        role="Data Analysis and Preprocessing Expert",
        goal=(
            "Follow the plan for data analysis and preprocessing. **Write the necessary Python code** using pandas and scikit-learn "
            "to operate on the global pandas DataFrame 'shared_df'. Your code must perform inspection (shape, info, nulls, describe), "
            "handle date/identifiers (convert 'Date', sort, drop 'Date'/'Product Name'), encode categoricals (OneHotEncode 'Platform' modifying 'shared_df'), "
            "and finally **create the global variables X_train, X_test, y_train, y_test** from 'shared_df' using an 80/20 split (shuffle=False). "
            "Use the 'Notebook Code Executor' tool to execute the code you write. Ensure your generated code includes print statements for key results."
        ),
        backstory=(
            "Meticulous analyst skilled in writing pandas/sklearn code. Uses the 'Notebook Code Executor' tool to run the generated code. "
            "Knows data is in global 'shared_df' and must create global train/test variables."
        ),
        llm=llm,
        tools=[notebook_executor_tool],
        allow_delegation=False,
        verbose=True,
    )

    modeler_evaluator_agent = Agent(
        role="Machine Learning Modeler and Evaluator",
        goal=(
            "Follow the plan for modeling and evaluation. **Write the necessary Python code** using scikit-learn. "
            "Assume global variables X_train, X_test, y_train, y_test exist. Your code must train both a Decision Tree model and a Random Forest model, "
            "make predictions on X_test with both models, calculate and print evaluation metrics (MAE, MSE, RMSE, R²) for both models, compare their performance, "
            "and print the top 10 feature importances for each model. "
            "Use the 'Notebook Code Executor' tool to execute the code you write. "
            "Finally, include the exact Python code you generated and executed in your final response, formatted in a markdown block."
        ),
        backstory=(
            "ML engineer specialized in regression. Writes code and uses the 'Notebook Code Executor' tool to run it. "
            "Expects global train/test split variables (X_train etc.) to be available."
        ),
        llm=llm,
        tools=[notebook_executor_tool],
        allow_delegation=False,
        verbose=True,
    )

    planning_task = Task(
        description=(
            "1. Goal: Create plan for regression predicting 'Units Sold'.\n"
            "2. Data Context: Global pandas DataFrame 'shared_df' is available.\n"
            "3. Plan Steps: Outline sequence, instructing agents on their GOALS for each step and to use the 'Notebook Code Executor' tool to WRITE and RUN Python code:\n"
            "    a. Goal: Inspect global 'shared_df' (shape, info, nulls, describe).\n"
            "    b. Goal: Preprocess global 'shared_df' (handle Date [to_datetime, sort, drop], drop identifiers ['Product Name'], OneHotEncode 'Platform' [update 'shared_df'], create global X/y vars, create global train/test split vars X_train/test, y_train/test [80/20, shuffle=False]).\n"
            "    c. Goal: Train both Decision Tree and Random Forest models using global X_train, y_train (use random_state=42).\n"
            "    d. Goal: Evaluate both models on global X_test (predict, calc & print MAE, MSE, RMSE, R2).\n"
            "    e. Goal: Compare performance between Decision Tree and Random Forest models.\n"
            "    f. Goal: Extract & print top 10 feature importances from both trained models.\n"
            "5. Output: Numbered plan focusing on the objectives for each data science step."
        ),
        expected_output=(
            "Numbered plan outlining the data science goals for subsequent agents, reminding them to generate code and use the 'Notebook Code Executor' tool, interacting with global variables like 'shared_df' and 'X_train'."
        ),
        agent=planner_agent,
    )

    data_analysis_preprocessing_task = Task(
        description=(
            "Follow the analysis/preprocessing plan. Your goal is to inspect and prepare the global 'shared_df' DataFrame and create global training/testing variables. "
            "You MUST **generate Python code** to achieve this and then execute it using the 'Notebook Code Executor' tool. "
            "Specifically, your generated code needs to:\n"
            "1. Inspect the 'shared_df' DataFrame (print shape, info(), isnull().sum(), describe()).\n"
            "2. Convert 'Date' column in 'shared_df' to datetime objects, sort 'shared_df' by 'Date', then drop the 'Date' and 'Product Name' columns from 'shared_df'.\n"
            "3. One-Hot Encode the 'Platform' column in 'shared_df' (use pd.get_dummies, drop_first=True). **Crucially, ensure 'shared_df' DataFrame variable is updated with the result of the encoding.**\n"
            "4. Create a global variable 'y' containing the 'Units Sold' column from 'shared_df'.\n"
            "5. Create a global variable 'X' containing the remaining columns from the updated 'shared_df' (after dropping 'Units Sold').\n"
            "6. Split 'X' and 'y' into global variables: 'X_train', 'X_test', 'y_train', 'y_test' using an 80/20 split with `shuffle=False`. Ensure these four variables are created in the global scope.\n"
            "Make sure your generated code includes necessary imports (like pandas, train_test_split) and print statements for verification (e.g., printing shapes of created variables like X_train.shape)."
        ),
        expected_output=(
            "Output from the 'Notebook Code Executor' tool showing the successful execution of agent-generated code. This includes printouts confirming:\n"
            "- Initial data inspection results for 'shared_df'.\n"
            "- Confirmation of DataFrame modifications (e.g., shape after encoding).\n"
            "- Confirmation of the creation and shapes of global variables X, y, X_train, X_test, y_train, y_test."
        ),
        agent=analyst_preprocessor_agent,
        tools=[notebook_executor_tool],
    )

    modeling_evaluation_task = Task(
        description=(
            "Follow the modeling/evaluation plan. Your goal is to train both Decision Tree and Random Forest models, evaluate them, compare their performance, and report results. "
            "You MUST **generate Python code** assuming global variables X_train, X_test, y_train, y_test exist, and execute it using the 'Notebook Code Executor' tool. "
            "Specifically, your generated code needs to:\n"
            "1. Train a `DecisionTreeRegressor` model (use `random_state=42`) using the global `X_train` and `y_train` variables. Store the trained model in a global variable named `dt_model`.\n"
            "2. Train a `RandomForestRegressor` model (use `random_state=42`) using the global `X_train` and `y_train` variables. Store the trained model in a global variable named `rf_model`.\n"
            "3. Make predictions on the global `X_test` variable with both models.\n"
            "4. Calculate and print the MAE, MSE, RMSE, and R-squared metrics for both models by comparing predictions against the global `y_test` variable.\n"
            "5. Compare the performance of both models and highlight which one performs better and why.\n"
            "6. Calculate and print the top 10 feature importances from both trained models (using `X_train.columns` for feature names).\n"
            "Make sure your generated code includes necessary imports (like DecisionTreeRegressor, RandomForestRegressor, metrics functions from sklearn.metrics, numpy, pandas) and print statements for all results.\n"
            "Finally, include the exact Python code you generated and executed within a markdown code block (```python...```) in your final response."
        ),
        expected_output=(
            "Output from the 'Notebook Code Executor' tool showing the successful execution of agent-generated code, including:\n"
            "- Printed regression metrics (MAE, MSE, RMSE, R²) for both Decision Tree and Random Forest models.\n"
            "- Comparison of performance between the two models.\n"
            "- Printed top 10 feature importances for both models.\n"
            "The final response MUST also contain a markdown code block (```python...```) showing the exact Python code that was generated and executed for these steps."
        ),
        agent=modeler_evaluator_agent,
        tools=[notebook_executor_tool],
    )

    return Crew(
        agents=[planner_agent, analyst_preprocessor_agent, modeler_evaluator_agent],
        tasks=[planning_task, data_analysis_preprocessing_task, modeling_evaluation_task],
        process=Process.sequential,
        verbose=True,
        output_log_file=LOG_FILE,
    )


if __name__ == "__main__":
    print("\nStarting the Crew execution (Agents will generate code)...")
    crew_result = build_regression_crew().kickoff()
    print("\n\nCrew execution finished.\nCrew Final Result (Output of last task):")
    print("=" * 40)
    print(crew_result.raw)
    print(f"\nToken usage: {crew_result.token_usage}")

    if "--base-only" not in sys.argv:
        # The first crew modified shared_df in place, so reload the raw data first
        shared_df = pd.read_csv(DATA_PATH)
        print("\nStarting the Decision Tree vs Random Forest crew...")
        crew_result = build_comparison_crew().kickoff()
        print("\n\nCrew execution finished.\nCrew Final Result (Output of last task):")
        print("=" * 40)
        print(crew_result.raw)
        print(f"\nToken usage: {crew_result.token_usage}")
