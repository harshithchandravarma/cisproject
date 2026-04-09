# Website Change Detector

A robust, highly-configurable Python Flask application designed to monitor websites for changes. It automatically verifies content, saves histories, and uses AWS S3 for storage. If a change is detected, it immediately sends an alert using AWS Simple Email Service (SES).

## Features
- **Dynamic Content Support**: Integrates Selenium in headless mode to process JavaScript-rendered pages out of the box.
- **Deep Differencing**: Robust hashing combined with granular diff algorithms to only report legitimate content variations.
- **AWS Integration**: Seamlessly saves website baselines to Secure AWS S3 buckets.
- **Email Alerts**: Automatically sends custom AWS SES alerts upon website modifications.
- **Production-Ready**: Configured strictly without hardcoded credentials, making it secure and optimal to run on AWS EC2 instances with IAM Role assignment.

---

## 🚀 Setup Steps

### Local Development

1. **Prerequisites**: Ensure you have Python 3.8+ installed.
2. **Environment Variables**:
   - Rename `.env.example` to `.env`.
   - Update it with your valid `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_REGION` (e.g. `ap-south-1`).
   - Set `S3_BUCKET_NAME` to an existing S3 bucket you own.
   - If using Email Alerts, set `SES_SENDER_EMAIL` to an AWS SES-verified email identity.
3. **Install Dependencies**:
   ```bash
   python -m venv venv
   # Windows: .\venv\Scripts\activate
   # Linux/Mac: source venv/bin/activate
   pip install -r website-change-detector/requirements.txt
   ```
4. **Run Application**:
   ```bash
   cd website-change-detector
   flask run
   ```
5. **Access UI**: Open `http://localhost:5000` in your browser.

---

## ☁️ AWS EC2 Deployment

To deploy this scalable application to an AWS EC2 instance:

1. **Launch EC2 Instance**: Choose Ubuntu or Amazon Linux 2 AMI.
2. **Setup IAM Role (Crucial Security Step)**:
   - **Do NOT** use `.env` files for secrets on AWS. 
   - Instead, assign an IAM Role to your EC2 instance granting `AmazonS3FullAccess` and `AmazonSESFullAccess` (or preferably, scoped policies tailored exactly to your resource ARNs). 
   - `Boto3` will automatically inherit the IAM Role avoiding the need for keys inside your environment.
3. **Connect and Install Python**:
   ```bash
   sudo apt update
   sudo apt install python3 python3-pip python3-venv nginx -y
   ```
4. **Clone Project**: `git clone https://github.com/harshithchandrvarma/cisproject.git`
5. **Setup Environment**:
   ```bash
   cd cisproject/website-change-detector
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   pip install gunicorn
   ```
6. **Create Env file (Non-secret configs)**:
   ```bash
   # Add configurations that are not secret credentials
   echo "S3_BUCKET_NAME=your_actual_bucket_name" >> .env
   echo "SES_SENDER_EMAIL=your_verified_ses_email@example.com" >> .env
   echo "AWS_REGION=ap-south-1" >> .env
   ```
7. **Run with Gunicorn (WSGI Server)**:
   Use a production WSGI server instead of Flask's dev server.
   ```bash
   # Run detached
   nohup gunicorn --bind 0.0.0.0:8000 app:app &
   ```
8. **Configure Nginx (Reverse Proxy)**:
   Set up Nginx to route traffic strictly on port 80 to your WSGI server on port 8000.
   ```nginx
   server {
       listen 80;
       server_name your_domain_or_ip;

       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
       }
   }
   ```
9. **Finalize**: Restart Nginx, and your web app will be accessible at your Elastic IP or Domain.

---

## 🔒 Security Best Practices

- **Never commit `.env` files**: All secret keys must remain excluded via the `.gitignore`.
- **Use IAM Roles**: When transferring code to AWS environments, strongly rely on IAM Roles. Under no circumstances should `AWS_ACCESS_KEY_ID` be baked into an AMI or an unencrypted configuration file on your server.
- **Key Rotation**: If you ever suspect a credential leak on GitHub, immediately revoke the compromised keys in your AWS IAM dashboard and generate new ones.
