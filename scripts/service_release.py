# Service-specific inputs to the shared Lambda coordinator.
SERVICE = "earnings"
RUNTIME_LOCK = "requirements-lambda.txt"
VERIFIER = "scripts/check_lambda_asset.py"
APPLICATION_TESTS = {"tests/test_aws_adapters.py", "tests/test_filing_contract.py", "tests/test_fiscal_consumer.py", "tests/test_fiscal_extractor.py", "tests/test_fiscal_runtime.py", "tests/test_lambda_handler.py", "tests/test_issuer_attribution.py", "tests/test_fiscal_demo.py"}
