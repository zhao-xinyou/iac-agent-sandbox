#!/usr/bin/env python3
import os

import aws_cdk as cdk

from static_site_cdk_stack import StaticSiteStack


app = cdk.App()
account = os.getenv("CDK_DEFAULT_ACCOUNT")
if not account:
    raise RuntimeError("AWSアカウントを取得できません。AWS CLIで認証してから実行してください。")

# CloudFront で利用する ACM 証明書は us-east-1 に置く必要があります。
region = "us-east-1"
StaticSiteStack(
    app,
    "StaticSiteStack",
    env=cdk.Environment(account=account, region=region),
    description="Private S3 static site delivered through CloudFront",
)

app.synth()
