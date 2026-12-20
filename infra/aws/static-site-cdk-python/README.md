# Python CDKで静的サイトを配信する

S3バケットを非公開にし、CloudFrontのOrigin Access Control（OAC）からだけ読めるようにするサンプルです。カスタムドメインを指定すると、ACM証明書とRoute 53のA/AAAAエイリアスもCDKで作成します。GitHub ActionsはAWS認証なしでCDKのCloudFormationテンプレートを生成します。AWSへのデプロイはローカルから手動で行います。

このサンプルは、静的サイトをAWSへ配置する最小構成のたたき台です。実運用では、ログ、監視、WAF、バックアップ、権限の分離などを環境の要件に合わせて追加してください。

## このサンプルでできること

- S3のパブリックアクセスをすべてブロックし、CloudFrontからだけ配信する
- HTTPS、圧縮、`index.html`を含むCloudFrontディストリビューションを作成する
- カスタムドメインを指定した場合だけ、ACM証明書とRoute 53のA/AAAAエイリアスを作成する
- GitHub ActionsでAWS認証なしの`cdk synth`を実行する

## ディレクトリ構成

```text
.
├── app.py                              # CDKアプリのエントリーポイント（us-east-1）
├── static_site_cdk_stack.py            # S3、CloudFront、任意のACM/Route 53
├── site/index.html                     # S3へ同期するサンプルサイト
├── github/                             # GitHub OIDC用のIAMポリシーテンプレート
├── requirements.txt                    # Python依存関係
└── cdk.json                            # CDK CLIの設定
```

## 構成

```mermaid
flowchart TB
  subgraph Delivery["サイト配信"]
    Browser["閲覧者のブラウザ"] -->|HTTPS| CloudFront["CloudFront"]
    Route53["Route 53: example.com のAlias"] -. DNS解決 .-> CloudFront
    ACM["ACM証明書: us-east-1"] -. TLS設定 .-> CloudFront
    CloudFront -->|OAC| S3["非公開S3"]
  end

  subgraph CI["CI（AWS認証なし）"]
    GitHub["GitHub Actions"] -->|cdk synth| CDK["AWS CDK CLI"]
    CDK --> CloudFormation["CloudFormationテンプレート"]
  end
```

カスタムドメインを使わない場合、Route 53とACM証明書は作成されず、CloudFrontが発行するドメイン名を使います。

GitHub ActionsからAWSリソースを作成したり、`site/`をS3へ同期したりするworkflowは現在用意していません。

## 前提

- AWSアカウントと、請求先を確認できる権限
- Route 53を使う場合は、登録済みドメインと公開ホストゾーン
- AWS CLI、Python 3.12、Node.js 22
- GitHub Actionsを有効にしたリポジトリ
- ローカルでデプロイする場合は、対象AWSアカウントを操作できるAWS CLIの認証情報

`app.py`はCloudFront向けACM証明書のリージョン要件に合わせ、スタックを`us-east-1`へ固定しています。別リージョンへ変更する場合は、証明書の配置要件とバケット名、IAMポリシーを合わせて見直してください。

`cdk synth`だけならAWS認証や`CDK_DEFAULT_ACCOUNT`は必要ありません。`cdk bootstrap`や`cdk deploy`を実行する場合は、AWS CLIで対象アカウントへ認証してください。

カスタムドメインを指定した場合は、CloudFrontにACM証明書を設定し、TLS 1.2以降のポリシーを適用します。カスタムドメインを使わない場合はCloudFrontのデフォルト証明書を使うため、独自のTLSポリシーは設定されません。

## ローカルで初回デプロイ

リポジトリのルートから作業します。

```bash
cd infra/aws/static-site-cdk-python
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm install --global aws-cdk@2
aws sts get-caller-identity
cdk --version
```

初めてCDKを使うAWSアカウント・リージョンでは、ブートストラップを一度実行します。CloudFormation実行ロールの権限を指定しない場合、CDKの既定設定は広い権限を使います。個人の検証用アカウントで手順を確認し、本番アカウントでは組織の権限設計に合わせて実行ロールを絞ってください。

```bash
cdk bootstrap aws://<ACCOUNT_ID>/us-east-1
```

まずCloudFrontの自動ドメインで試す場合:

```bash
cdk deploy StaticSiteStack
```

デプロイ前にテンプレートだけ確認する場合は、次を実行します。`cdk synth`はAWSへリソースを作成しません。

```bash
cdk synth StaticSiteStack
```

カスタムドメインを使う場合、`domain_name`は公開するホスト名、`hosted_zone_name`はRoute 53のゾーン名です。たとえば`www.example.com`を公開し、ゾーンが`example.com`なら次のように指定します。

```bash
cdk deploy StaticSiteStack \
  -c domain_name=www.example.com \
  -c hosted_zone_id=Z0123456789EXAMPLE \
  -c hosted_zone_name=example.com
```

CDKの出力にある`BucketName`へファイルを配置します。`DistributionId`でキャッシュを無効化できます。

```bash
aws s3 sync site/ s3://<BUCKET_NAME>/ --delete
aws cloudfront create-invalidation --distribution-id <DISTRIBUTION_ID> --paths "/*"
```

`cdk deploy`の出力には、次の値が表示されます。

| 出力 | 用途 |
| --- | --- |
| `BucketName` | `aws s3 sync`の同期先 |
| `DistributionId` | CloudFrontキャッシュの無効化 |
| `CloudFrontUrl` | カスタムドメイン未使用時のアクセス先 |
| `CustomDomainUrl` | カスタムドメイン指定時のアクセス先 |

## GitHub ActionsのCI

`.github/workflows/cdk-ci.yml`だけを使い、AWS認証なしで`cdk synth`を実行します。PRと`main`へのpushが対象です。AWSリソースの作成、S3へのファイル同期、CloudFrontのキャッシュ無効化は行いません。

次のパスに変更があった場合に自動実行されます。

```text
infra/aws/static-site-cdk-python/**
.github/workflows/cdk-ci.yml
```

`github/oidc-trust-policy.json`と`github/oidc-deploy-policy-template.json`は、将来GitHub Actionsからのデプロイを有効にする場合の参考ファイルです。現在のworkflowからは参照していません。

## 低コストで使うポイント

- ACMの公開証明書は無料です。証明書を使うCloudFront向けACMリソースは`us-east-1`に作ります。
- 公開Route 53標準ホストゾーンは、最初の25ゾーンまで1ゾーンあたり月$0.50です。DNSクエリにも料金がかかります。
- CloudFrontには利用枠・プランがあり、適用条件や内容は変更されることがあります。S3ストレージ、リクエスト、Route 53、ログなど別サービスの料金も確認してください。
- 使わない期間はS3へ静的ファイルを置いているだけでも料金が発生する可能性があります。CloudFrontのデータ転送、リクエスト、無効化回数も確認します。
- 独自ドメインを既に別DNSで管理している場合、Route 53ホストゾーンを新設せず、そのDNS側にCloudFrontのエイリアスを設定する方法もあります。このサンプルはRoute 53を使う例です。

## 免責事項

このサンプルは学習・検証用であり、本番環境で必要になる要件をすべて満たすものではありません。`cdk deploy`やGitHub Actionsの実行によってAWSリソースが作成され、料金が発生する場合があります。デプロイ前にAWSアカウント、リージョン、IAM権限、ドメイン設定、料金を確認してください。

CDK Bootstrapの実行ロールやOIDC用ポリシーは、環境によっては広い権限を含みます。組織のセキュリティ基準に合わせて内容をレビューし、必要な権限に絞ってください。このサンプルの利用によるデータ消失、誤配信、セキュリティ上の問題、請求額、その他の損害について、作者は責任を負いません。

## 削除するとき

`SiteBucket`は誤操作によるデータ消失を避けるため`RETAIN`にしています。`cdk destroy`を実行してもS3バケットは残ります。請求を止めるには、必要なデータを保存したうえでバケット内のオブジェクトを削除し、空になったバケットをS3コンソールまたはAWS CLIで削除してください。カスタムドメインを使った場合は、CloudFront、証明書、Route 53レコードも削除されたことを確認します。

```bash
aws s3 rm s3://<BUCKET_NAME>/ --recursive
aws s3api delete-bucket --bucket <BUCKET_NAME> --region us-east-1
```

バケット削除は元に戻せません。バケット名と対象AWSアカウントを確認してから実行してください。

## 参考リンク

- [AWS CDK v2: Python](https://docs.aws.amazon.com/cdk/v2/guide/work-with-cdk-python.html)
- [AWS CDK: S3 originとOAC](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_cloudfront_origins-readme.html)
- [CloudFrontで使うACM証明書のリージョン要件](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html)
- [GitHub Actions: AWS OIDC](https://docs.github.com/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services)
- [Route 53料金](https://aws.amazon.com/route53/pricing/)
- [CloudFront料金](https://aws.amazon.com/cloudfront/pricing/)
