# AWS Dev Release

The deploy workflow is deliberately manual (`workflow_dispatch`). It builds the backend image from the selected commit, pushes an immutable commit-SHA tag to ECR, then waits at the protected GitHub Environment before Terraform changes ECS. Push and pull-request workflows never publish or deploy.

## One-time setup

1. In AWS IAM, add the GitHub Actions OIDC identity provider `token.actions.githubusercontent.com` with audience `sts.amazonaws.com`. Create two roles with web identity trust, no long-lived access keys, and conditions restricted to this repository. The image role should trust `repo:OWNER/REPOSITORY:ref:refs/heads/main`; allow ECR authorization and push actions only for the DataGate repository. The deploy role should trust `repo:OWNER/REPOSITORY:environment:dev`; grant the Terraform-managed resource permissions scoped to this dev stack, plus read/write access to the Terraform state bucket and lock file.
2. Create a private, encrypted, versioned S3 bucket for Terraform state before the first init. This bucket is external bootstrap infrastructure and is not deleted by this stack. Terraform state contains sensitive secret values; restrict its bucket policy and role access accordingly.
3. Create GitHub repository variables: `AWS_ECR_ROLE_ARN`, `AWS_DEPLOY_ROLE_ARN`, `AWS_REGION`, `ECR_REPOSITORY_URI`, `S3_BUCKET_NAME`, and `TF_STATE_BUCKET`. `S3_BUCKET_NAME` must be globally unique and match the value passed to the first Terraform apply; `ECR_REPOSITORY_URI` is the `ecr_repository_url` Terraform output.
4. Create a GitHub Environment named `dev`, add required reviewers, and disallow self-review if the repository plan supports that setting. The deploy job pauses for this approval after image publication.
5. Copy `infrastructure/terraform/environments/dev/terraform.tfvars.example` to a local ignored `terraform.tfvars` or pass `bucket_name` explicitly. Initialize with the state bucket and apply once with `deploy_services=false` so the ECR repository and infrastructure exist before the first image. See the exact commands in `docs/DEMO.md`.

## Release

Open **Actions > Publish and deploy dev > Run workflow**, select `main`, and dispatch. The workflow pushes the commit-tagged image first. A reviewer approves the `dev` deployment job; it then runs Terraform against the remote state and enables one API and one worker task. The deployment role must have permission to update only this dev stack; its precise policy depends on the account's resource naming and organization-level controls.

Never add AWS access keys as GitHub secrets. GitHub variables contain role ARNs and resource names, not credentials.
