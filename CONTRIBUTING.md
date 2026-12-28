# Contributing

Samson Eromonsei ([@erosons](https://github.com/erosons)) maintains this project and merges every change.

1. Create a branch from `main`.
2. Make one focused change, with tests.
3. Run the checks:

   ```shell
   pip install -e ".[dev]"
   ruff check .
   ruff format .
   pytest
   ```

4. Open a pull request and complete the template, including the AI assistance section.

Never commit real company data, customer data, passwords, or tokens. Examples must use invented data.

By contributing, you agree that your work is licensed under Apache 2.0.
