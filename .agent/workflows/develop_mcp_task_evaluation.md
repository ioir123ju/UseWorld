---
description: Develop and verify an MCP task evaluation flow (Data Gen -> Solve -> Eval)
---

This workflow guides you through implementing the data generation, solution (for verification), and evaluation logic for a new MCP task, and then updating the task configuration.

Prerequisites:
- A task configuration file (JSON) exists in `evaluation_examples/examples/mcp_*/`.

1. **Read Task Configuration**
   - Ask the user for the target task configuration file path (e.g., `evaluation_examples/examples/mcp_finance/finance_bill_audit.json`).
   - Read the file to understand the `instruction`, required environment, and expected output.

2. **Analyze Dependencies and Requirements**
   - Determine what files need to be generated (e.g., fake resumes, invoices, spreadsheets, Truth Files) to set up the task environment.
   - Determine what the "result" of the task should be (e.g., a specific Excel file, a modified text file).
   - Identify the evaluation criteria (e.g., checking specific columns in a CSV, comparing file content).

3. **Implement Data Generation**
   - Create a Python script in `tools/test/` named `generate_<task_name>_data.py`.
   - **Note**: The generated mandatory resource files should be placed in `assets/task_dependency/mcp_**` (where `**` typically corresponds to the specific task subdirectory, e.g., `mcp_finance`).
   - Implement logic to create the required starting files (dependencies).
   - *Goal*: Run this locally to create the "Before" state.

4. **Implement Task Solver (Bypass VM)**
   - Create a Python script in `tools/test/` named `<task_name>.py`.
   - **Note**: The result files of the task execution should be placed in `cache`. (During local testing, this directory is used to store the Solver's output).
   - Implement the logic that the Agent *should* perform (e.g., read the generated files, process them, and output the result).
   - *Goal*: Run this locally to create the "After" state (the result file).

5. **Implement Evaluation Function**
   - Edit `desktop_env/evaluators/metrics/general.py`.
   - Add a new evaluation function (e.g., `check_<task_name>`).
   - This function should accept the path to the result file and rules/expected values, and return 1.0 (pass) or 0.0 (fail).
   - Use existing helper functions in `general.py` if possible.

6. **Implement Verification Script**
   - Create a Python script in `tools/test/` named `test_<task_name>_evaluation.py`.
   - This script should:
     1. Import and run the Data Generation script (Step 3).
     2. Import and run the Task Solver script (Step 4).
     3. Call the Evaluation Function (Step 5) with the generated result.
     4. Assert that the evaluation score is 1.0.

7. **Run Verification**
   - Execute the verification script: `python tools/test/test_<task_name>_evaluation.py`.
   - Ensure it passes. If not, debug the solver or the evaluator.

8. **Update Task Configuration**
   - Update the original JSON config file.
   - **Config Section**: Add an `upload_file` entry to upload `tools/test/generate_<task_name>_data.py` (and any other assets) to the VM.
   - **Command Section**: Update the setup command to run the generated script inside the VM (e.g., `python3 /path/to/generate_...`).
   - **Evaluator Section**: Update `evaluator.func` to the new function name and provide necessary `expected` parameters.
   - **Important Note on Paths**:
     - In the evaluation configuration of the task JSON file, the paths for `result` and `expected` should be set under `/home/user/`.
     - `/home/user/` corresponds to the following in local testing/mapping logic:
       - `result`: Corresponds to the `cache` directory on the host machine.
       - `expected`: Corresponds to the `assets/task_dependency/mcp_**` directory on the host machine.

9. **Final Review**
   - Confirm that the local logic mirrors what needs to happen in the VM.