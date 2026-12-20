# Python CDKで静的サイトを配信する

S3バケットを非公開にし、CloudFrontのOrigin Access Control（OAC）からだけ読めるようにするサンプルです。カスタムドメインを指定すると、ACM証明書とRoute 53のA/AAAAエイリアスもCDKで作成します。GitHub ActionsはOIDCでAWSロールを引き受け、CDKのデプロイとサイトファイルの配置を行います。

このサンプルは、静的サイトをAWSへ配置する最小構成のたたき台です。実運用では、ログ、監視、WAF、バックアップ、権限の分離などを環境の要件に合わせて追加してください。

## このサンプルでできること

- S3のパブリックアクセスをすべてブロックし、CloudFrontからだけ配信する
- HTTPS、圧縮、`index.html`を含むCloudFrontディストリビューションを作成する
- カスタムドメインを指定した場合だけ、ACM証明書とRoute 53のA/AAAAエイリアスを作成する
- GitHub Actionsから長期アクセスキーを使わず、OIDCでCDKデプロイとサイト同期を行う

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

  subgraph CI_CD["CI/CD"]
    GitHub["GitHub Actions"] -->|OIDC| Role["AWS IAMロール"]
    Role -->|CDK deploy| CloudFormation["CloudFormation"]
    Role -->|S3 sync| S3
    Role -->|Invalidation| CloudFront
    CloudFormation --> CloudFront
    CloudFormation --> S3
  end
```

カスタムドメインを使わない場合、Route 53とACM証明書は作成されず、CloudFrontが発行するドメイン名を使います。

## 前提

- AWSアカウントと、請求先を確認できる権限
- Route 53を使う場合は、登録済みドメインと公開ホストゾーン
- AWS CLI、Python 3.12、Node.js 22
- GitHub Actionsを有効にしたリポジトリ
- ローカルでCDKを実行する場合は、対象AWSアカウントを操作できるAWS CLIの認証情報

`app.py`はCloudFront向けACM証明書のリージョン要件に合わせ、スタックを`us-east-1`へ固定しています。別リージョンへ変更する場合は、証明書の配置要件とバケット名、IAMポリシーを合わせて見直してください。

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

## GitHub ActionsのOIDC設定

長期間有効なアクセスキーをGitHubに保存しません。GitHub ActionsがOIDCトークンを提示し、AWS IAMロールを一時的に引き受けます。

### 1. CDKブートストラップ

上のローカル初回デプロイを済ませます。サンプルのポリシーは、既定のCDK bootstrap qualifier `hnb659fds` を使います。

### 2. AWS IAMにGitHub OIDCプロバイダーを登録

IAMのIdentity providersで次を登録します。

- Provider URL: `https://token.actions.githubusercontent.com`
- Audience: `sts.amazonaws.com`

同じプロバイダーが既にアカウントにある場合は重ねて作成しません。

### 3. IAMロールを作成

`github/oidc-trust-policy.json`の`<ACCOUNT_ID>`をAWSアカウントIDに置き換え、GitHub OIDC用ロールの信頼ポリシーとして設定します。信頼対象はこのリポジトリの`main`ブランチに限定しています。

`github/oidc-deploy-policy-template.json`の`<ACCOUNT_ID>`を同じアカウントIDに置き換え、作成したロールにインラインポリシーまたは管理ポリシーとして追加します。別のCDK bootstrap qualifierを使う場合は、3つのCDKロール名も実環境に合わせて変更してください。

CDK bootstrapのCloudFormation実行ロールは、CDKアプリが作るAWSリソースを変更します。既定のbootstrapは広い実行権限を持つため、OIDCの信頼条件をmainブランチに絞り、PRからデプロイするワークフローを作らないでください。組織や本番環境ではCloudFormation実行ポリシーも必要なサービス・リソースに絞ります。

### 4. GitHub Actions変数を登録

リポジトリのSettings → Secrets and variables → Actions → Variablesに、次を登録します。

| 変数 | 値 |
|---|---|
| `AWS_ROLE_ARN` | 作成したIAMロールのARN |
| `DOMAIN_NAME` | 任意。例: `www.example.com` |
| `HOSTED_ZONE_ID` | 任意。Route 53公開ホストゾーンID |
| `HOSTED_ZONE_NAME` | 任意。例: `example.com` |

カスタムドメインを使わない場合、最後の3変数は空欄のままにします。ドメインの3変数を一部だけ設定するとCDKがエラーにします。

### 5. デプロイ

PRでは`.github/workflows/cdk-ci.yml`がAWS認証なしで`cdk synth`を実行し、CloudFormationテンプレートを生成できるか確認します。`main`へのpush、またはActions画面からの手動実行では`.github/workflows/static-site-sample.yml`がOIDCでロールを引き受け、CDKインフラをデプロイしてから`site/`をS3へ同期し、CloudFrontのキャッシュを無効化します。PRからAWSへデプロイするworkflowは用意していません。

どちらのworkflowも、次のパスに変更があった場合に自動実行されます。

```text
infra/aws/static-site-cdk-python/**
.github/workflows/<対象workflow>
```

GitHub Actionsのデプロイは`cdk deploy --require-approval never`を使います。OIDCロールの信頼ポリシーを`main`ブランチに限定し、PRや任意ブランチからデプロイできる設定にしないでください。

### OIDC用ファイル

- `github/oidc-trust-policy.json`: GitHubリポジトリの`main`ブランチだけを信頼するIAMロールの信頼ポリシー
- `github/oidc-deploy-policy-template.json`: CDK Bootstrapロールの引き受け、S3同期、CloudFront無効化に必要な権限のテンプレート

これらのJSONは`<ACCOUNT_ID>`とリポジトリ名を実環境に合わせて確認してから使ってください。サンプルの信頼ポリシーは`zhao-xinyou/iac-sandbox`を対象にしています。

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
