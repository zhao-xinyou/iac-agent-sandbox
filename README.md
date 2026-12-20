# iac-agent-sandbox

Infrastructure-as-code samples and experiments.

## Examples

- [Python CDK static site with private S3, CloudFront, ACM, Route 53, and GitHub Actions OIDC](infra/aws/static-site-cdk-python/README.md)

The CDK sample has a pull request CI workflow that runs `cdk synth` without AWS credentials. Deployment runs from `main` through a separate GitHub Actions OIDC workflow.
