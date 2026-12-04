# SalesCRM – Sales & Lead Management System

A web-based Customer Relationship Management (CRM) application built using **Python, Flask, and MongoDB**. SalesCRM helps businesses manage customer leads, track sales opportunities, organize follow-ups, and monitor sales performance through an interactive dashboard.

🌐 **Live Demo:** https://salescrm-fqtw.onrender.com

💻 **GitHub Repository:** https://github.com/yojitLex/SalesCRM

---

## 🚀 Features

### 1. Dashboard
- Overview of total leads, contacts, opportunities, and tasks.
- Quick access to important CRM modules.
- Sales activity overview.

### 2. Lead Management
- Create, view, edit, and delete leads.
- Search leads by name, email, or company.
- Filter leads based on their status.
- Assign and reassign leads to salespeople.
- Detect duplicate leads.
- Import and export leads using CSV files.

### 3. Lead Pipeline
- Kanban-style lead management board.
- Track leads through five stages:
  - New
  - Contacted
  - Qualified
  - Converted
  - Lost

### 4. Follow-up Management
- Schedule customer follow-ups.
- Record calls, emails, meetings, and notes.
- View follow-up history for each lead.
- Set follow-up reminders.
- Track overdue, today's, and upcoming follow-ups.
- Reschedule follow-up activities.

### 5. Team Collaboration
- Shared comments between Admin and assigned Salespersons.
- Like and unlike comments.
- Edit and delete comments based on user permissions.
- Notifications for team activities.

### 6. Contact Management
- Add, view, edit, and delete customer contacts.
- Organize customer information.

### 7. Opportunity Management
- Track sales opportunities.
- Manage opportunity stages.
- Monitor potential and won revenue.

### 8. Task Management
- Create and manage tasks.
- Update task information and status.
- Track pending and completed activities.

### 9. Advanced Reports & Analytics
- Monthly lead generation trends.
- Lead conversion rate.
- Lead status distribution.
- Salesperson performance comparison.
- Revenue analytics.
- Opportunity pipeline analysis.
- Interactive charts using Chart.js.

### 10. User Authentication & Role Management
- User registration and login.
- Secure password hashing using Flask-Bcrypt.
- Admin and Salesperson roles.
- Role-based access control.
- Admin user management.
- Activate and deactivate salesperson accounts.
- Salespersons can access only their assigned leads.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| MongoDB Atlas | Cloud database |
| PyMongo | MongoDB integration |
| Flask-Login | User authentication |
| Flask-Bcrypt | Password hashing |
| HTML5 | Frontend structure |
| CSS3 | Styling and responsive design |
| JavaScript | Frontend interactions |
| Chart.js | Data visualization |
| Git & GitHub | Version control |
| Render | Cloud deployment |

---

## 📁 Project Structure

```text
SalesCRM/
│
├── app.py
├── create_admin.py
├── requirements.txt
├── .gitignore
├── .env
│
├── static/
│   └── style.css
│
└── templates/
    ├── dashboard.html
    ├── leads.html
    ├── contacts.html
    ├── opportunities.html
    ├── tasks.html
    ├── reports.html
    ├── notifications.html
    └── ...
```

---

## ⚙️ Installation & Setup

### Prerequisites

- Python installed
- MongoDB Atlas account or local MongoDB installation
- Git
- Visual Studio Code (recommended)

### Step 1: Clone the repository

```bash
git clone https://github.com/yojitLex/SalesCRM.git
```

### Step 2: Navigate to the project

```bash
cd SalesCRM
```

### Step 3: Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 5: Configure environment variables

Create a `.env` file in the project root directory.

```env
MONGO_URI=your_mongodb_connection_string
SECRET_KEY=your_secret_key
```

Replace the example values with your own credentials.

**Important:** Never upload your `.env` file or database credentials to GitHub.

### Step 6: Create an Admin account

```bash
python create_admin.py
```

Follow the terminal prompts to create your Admin username and password.

### Step 7: Run the application

```bash
python app.py
```

Open your browser:

```text
http://127.0.0.1:5000/
```

---

## ☁️ Deployment

SalesCRM is deployed using **Render**, with MongoDB Atlas providing cloud database storage.

- Source code hosted on GitHub.
- Application deployed as a Render Web Service.
- Database hosted on MongoDB Atlas.
- Gunicorn used as the production WSGI server.
- Environment variables configured through Render.

**Live Application:** https://salescrm-fqtw.onrender.com

---

## 🔐 Security

- Passwords are hashed using Flask-Bcrypt.
- Login sessions managed using Flask-Login.
- Role-based access restrictions.
- Environment variables used for sensitive configuration.
- Database credentials excluded from version control.

---

## 🎯 Project Objective

The main objective of SalesCRM is to develop a practical CRM application that demonstrates full-stack web development, database integration, authentication, role-based authorization, sales workflow management, and business analytics.

This project was developed to gain practical experience in Python web development and real-world business application design.

---

## 👨‍💻 Developer

**Yojit Vignesh S**

GitHub: https://github.com/yojitLex

---

⭐ If you find this project useful, consider giving the repository a star!