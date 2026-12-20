from aws_cdk import (
    CfnOutput,
    RemovalPolicy,
    Stack,
    aws_certificatemanager as acm,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_route53 as route53,
    aws_route53_targets as targets,
    aws_s3 as s3,
)
from constructs import Construct


class StaticSiteStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        bucket = s3.Bucket(
            self,
            "SiteBucket",
            bucket_name=f"static-site-{self.account}-{self.region}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            versioned=False,
            removal_policy=RemovalPolicy.RETAIN,
        )

        domain_name = self.node.try_get_context("domain_name")
        hosted_zone_id = self.node.try_get_context("hosted_zone_id")
        hosted_zone_name = self.node.try_get_context("hosted_zone_name")
        domain_settings = (domain_name, hosted_zone_id, hosted_zone_name)
        if any(domain_settings) and not all(domain_settings):
            raise ValueError(
                "カスタムドメインを使う場合は domain_name、hosted_zone_id、"
                "hosted_zone_name をすべて指定してください。"
            )

        certificate = None
        hosted_zone = None
        domain_names = []
        if domain_name:
            domain_name = domain_name.rstrip(".")
            hosted_zone_name = hosted_zone_name.rstrip(".")
            if domain_name != hosted_zone_name and not domain_name.endswith(
                f".{hosted_zone_name}"
            ):
                raise ValueError(
                    "domain_name は hosted_zone_name の中にある名前を指定してください。"
                )
            hosted_zone = route53.HostedZone.from_hosted_zone_attributes(
                self,
                "HostedZone",
                hosted_zone_id=hosted_zone_id,
                zone_name=hosted_zone_name,
            )
            certificate = acm.Certificate(
                self,
                "SiteCertificate",
                domain_name=domain_name,
                validation=acm.CertificateValidation.from_dns(hosted_zone),
            )
            domain_names = [domain_name]

        distribution = cloudfront.Distribution(
            self,
            "SiteDistribution",
            default_root_object="index.html",
            domain_names=domain_names,
            certificate=certificate,
            minimum_protocol_version=(
                cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021
                if certificate is not None
                else None
            ),
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
                viewer_protocol_policy=(
                    cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS
                ),
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                compress=True,
            ),
            comment="Static site sample: private S3 origin with CloudFront OAC",
        )

        if domain_name and hosted_zone:
            relative_record_name = (
                None
                if domain_name == hosted_zone_name
                else domain_name[: -(len(hosted_zone_name) + 1)]
            )
            route53.ARecord(
                self,
                "SiteAliasA",
                zone=hosted_zone,
                record_name=relative_record_name,
                target=route53.RecordTarget.from_alias(
                    targets.CloudFrontTarget(distribution)
                ),
            )
            route53.AaaaRecord(
                self,
                "SiteAliasAAAA",
                zone=hosted_zone,
                record_name=relative_record_name,
                target=route53.RecordTarget.from_alias(
                    targets.CloudFrontTarget(distribution)
                ),
            )

        CfnOutput(self, "BucketName", value=bucket.bucket_name)
        CfnOutput(self, "DistributionId", value=distribution.distribution_id)
        CfnOutput(
            self,
            "CloudFrontUrl",
            value=f"https://{distribution.distribution_domain_name}",
        )
        if domain_name:
            CfnOutput(self, "CustomDomainUrl", value=f"https://{domain_name}")
