from flask import Flask, render_template, request, redirect, url_for, flash, Response
import csv
import re
from io import StringIO
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
from pymongo import MongoClient
from bson.objectid import ObjectId
from dotenv import load_dotenv
from datetime import datetime
import os

# Load environment variables
load_dotenv()

# Initialize Flask
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-key")

bcrypt = Bcrypt(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
from functools import wraps

def admin_required(view_function):
    @wraps(view_function)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != "Admin":
            flash("Access denied! Admin privileges required.")
            return redirect(url_for("dashboard"))

        return view_function(*args, **kwargs)

    return decorated_function
app.secret_key = os.getenv("SECRET_KEY", "crm-development-key")

# MongoDB connection
mongo_uri = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017"
)

client = MongoClient(mongo_uri)
db = client["crm_database"]
leads_collection = db["leads"]
contacts_collection = db["contacts"]
opportunities_collection = db["opportunities"]
tasks_collection = db["tasks"]
users_collection = db["users"]
activities_collection = db["lead_activities"]
comments_collection = db["lead_comments"]
notifications_collection = db["notifications"]

class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data["_id"])
        self.username = user_data["username"]
        self.role = user_data["role"]

@login_manager.user_loader
def load_user(user_id):
    user_data = users_collection.find_one({"_id": ObjectId(user_id)})

    if user_data:
        return User(user_data)

    return None

@app.context_processor
def inject_unread_notifications():

    if current_user.is_authenticated:
        unread_count = notifications_collection.count_documents({
            "recipient_id": current_user.id,
            "is_read": False
        })
    else:
        unread_count = 0

    return {
        "unread_notifications_count": unread_count
    }

# Verify MongoDB connection
try:
    client.admin.command("ping")
    print("MongoDB Connected Successfully!")
except Exception as e:
    print("MongoDB Connection Error:", e)


# -------------------------
# DASHBOARD
# -------------------------


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = "Salesperson"

        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("register"))

        if users_collection.find_one({"username": username}):
            flash("Username already exists.")
            return redirect(url_for("register"))

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        users_collection.insert_one({
            "username": username,
            "password": hashed_password,
            "role": role,
            "is_active": True
        })

        flash("Registration successful. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")



@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user_data = users_collection.find_one({"username": username})

        if user_data and bcrypt.check_password_hash(
            user_data["password"], password
        ):

            # Check whether the account is active
            if user_data.get("is_active", True) is False:
                flash("Your account has been deactivated. Please contact the Admin.")
                return redirect(url_for("login"))

            user = User(user_data)
            login_user(user)

            flash("Login successful!")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.")

    return render_template("login.html")



@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("login"))



@app.route("/")
@login_required
def dashboard():

    total_leads = leads_collection.count_documents({})
    new_leads = leads_collection.count_documents(
        {"status": "New"}
    )
    converted_leads = leads_collection.count_documents(
        {"status": "Converted"}
    )
    lost_leads = leads_collection.count_documents(
        {"status": "Lost"}
    )

    leads = list(
        leads_collection.find().sort("_id", -1).limit(10)
    )

    return render_template(
        "dashboard.html",
        total_leads=total_leads,
        new_leads=new_leads,
        converted_leads=converted_leads,
        lost_leads=lost_leads,
        leads=leads
    )


# -------------------------
# ADD NEW LEAD
# -------------------------



@app.route("/add-lead", methods=["GET", "POST"])
@login_required
def add_lead():

    salespeople = list(
        users_collection.find(
            {"role": "Salesperson"},
            {"username": 1}
        )
    )

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        company = request.form.get("company", "").strip()
        status = request.form.get("status", "New")

        if not all([name, email, phone, company]):
            flash("Please fill in all required fields.", "error")
            return render_template(
                "add_lead.html",
                salespeople=salespeople
            )
                # Check for duplicate email addresses
        existing_lead = leads_collection.find_one({
            "email": {
                "$regex": "^" + re.escape(email) + "$",
                "$options": "i"
            }
        })

        if existing_lead:
            flash("A lead with this email address already exists.", "error")
            return render_template(
                "add_lead.html",
                salespeople=salespeople
            )
        allowed_statuses = [
            "New", "Contacted", "Qualified",
            "Converted", "Lost"
        ]

        if status not in allowed_statuses:
            flash("Invalid lead status.", "error")
            return render_template(
                "add_lead.html",
                salespeople=salespeople
            )

        if current_user.role == "Admin":
            assigned_to = request.form.get("assigned_to", "")

            if not ObjectId.is_valid(assigned_to):
                flash("Please select a valid Salesperson.", "error")
                return render_template(
                    "add_lead.html",
                    salespeople=salespeople
                )

            selected_user = users_collection.find_one({
                "_id": ObjectId(assigned_to),
                "role": "Salesperson"
            })

            if selected_user is None:
                flash("Selected Salesperson does not exist.", "error")
                return render_template(
                    "add_lead.html",
                    salespeople=salespeople
                )
        else:
            assigned_to = current_user.id

        next_followup_date = request.form.get("next_followup_date", "").strip()
        next_followup_time = request.form.get("next_followup_time", "").strip()

        lead = {
            "name": name,
            "email": email,
            "phone": phone,
            "company": company,
            "status": status,
            "created_by": current_user.id,
            "assigned_to": assigned_to,
            "next_followup_date": next_followup_date or None,
            "next_followup_time": next_followup_time or None,
            "created_at": datetime.now()
        }

        leads_collection.insert_one(lead)

        flash("Lead added successfully!", "success")

        return redirect(url_for("dashboard"))

    return render_template(
        "add_lead.html",
        salespeople=salespeople
    )



# -------------------------
# VIEW ALL LEADS
# -------------------------



@app.route("/leads")
@login_required
def view_leads():

    salespeople = list(
        users_collection.find(
            {"role": "Salesperson"},
            {"username": 1}
        )
    )

    search_query = request.args.get("search", "").strip()
    status_filter = request.args.get("status", "").strip()

    query = {}

    # Restrict Salespersons to their assigned leads
    if current_user.role != "Admin":
        query["assigned_to"] = current_user.id

    # Search by name, email, or company
    if search_query:
        query["$or"] = [
            {"name": {"$regex": search_query, "$options": "i"}},
            {"email": {"$regex": search_query, "$options": "i"}},
            {"company": {"$regex": search_query, "$options": "i"}}
        ]

    # Filter by lead status
    allowed_statuses = [
        "New", "Contacted", "Qualified",
        "Converted", "Lost"
    ]

    if status_filter in allowed_statuses:
        query["status"] = status_filter

    leads = list(
        leads_collection.find(query).sort("_id", -1)
    )

    return render_template(
        "leads.html",
        leads=leads,
        salespeople=salespeople,
        search_query=search_query,
        status_filter=status_filter
    )

@app.route("/export-leads")
@login_required
def export_leads():

    query = {}

    # Salespersons can only export their assigned leads
    if current_user.role != "Admin":
        query["assigned_to"] = current_user.id

    leads = list(leads_collection.find(query))

    output = StringIO()
    writer = csv.writer(output)

    # CSV column headings
    writer.writerow([
        "Name",
        "Email",
        "Phone",
        "Company",
        "Status",
        "Created At"
    ])

    # Lead records
    for lead in leads:
        writer.writerow([
            lead.get("name", ""),
            lead.get("email", ""),
            lead.get("phone", ""),
            lead.get("company", ""),
            lead.get("status", ""),
            str(lead.get("created_at", ""))
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=crm_leads.csv"
        }
    )

@app.route("/import-leads", methods=["POST"])
@login_required
def import_leads():

    file = request.files.get("csv_file")

    if not file or file.filename == "":
        flash("Please select a CSV file.", "error")
        return redirect(url_for("view_leads"))

    if not file.filename.lower().endswith(".csv"):
        flash("Only CSV files are allowed.", "error")
        return redirect(url_for("view_leads"))

    try:
        content = file.read().decode("utf-8-sig")
        reader = csv.DictReader(StringIO(content))

        required_columns = ["name", "email", "phone", "company", "status"]

        if not reader.fieldnames or not all(
            column in reader.fieldnames for column in required_columns
        ):
            flash(
                "CSV must contain: name, email, phone, company, status.",
                "error"
            )
            return redirect(url_for("view_leads"))

        allowed_statuses = [
            "New", "Contacted", "Qualified", "Converted", "Lost"
        ]

        imported_leads = []
        skipped_duplicates = 0

        # Collect existing email addresses
        existing_emails = {
            (lead.get("email") or "").strip().lower()
            for lead in leads_collection.find({}, {"email": 1})
            if lead.get("email")
        }

        # Track emails within the uploaded CSV
        seen_emails = set()

        for row in reader:

            name = (row.get("name") or "").strip()
            status = (row.get("status") or "New").strip()

            if not name or status not in allowed_statuses:
                continue

            email = (row.get("email") or "").strip()
            email_lower = email.lower()

            # Skip duplicate emails
            if email_lower and (
                email_lower in existing_emails
                or email_lower in seen_emails
            ):
                skipped_duplicates += 1
                continue

            if email_lower:
                seen_emails.add(email_lower)

            imported_leads.append({
                "name": name,
                "email": email,
                "phone": (row.get("phone") or "").strip(),
                "company": (row.get("company") or "").strip(),
                "status": status,
                "created_by": current_user.id,
                "assigned_to": (
                    current_user.id
                    if current_user.role != "Admin"
                    else None
                ),
                "created_at": datetime.now()
            })

        if imported_leads:
            leads_collection.insert_many(imported_leads)

        if imported_leads or skipped_duplicates:
            flash(
                f"{len(imported_leads)} leads imported successfully. "
                f"{skipped_duplicates} duplicate leads skipped.",
                "success" if imported_leads else "error"
            )
        else:
            flash("No valid leads found in the CSV file.", "error")

    except UnicodeDecodeError:
        flash("Invalid CSV file encoding.", "error")

    return redirect(url_for("view_leads"))

@app.route("/lead-pipeline")
@login_required
def lead_pipeline():

    query = {}

    # Salespersons can only see their assigned leads
    if current_user.role != "Admin":
        query["assigned_to"] = current_user.id

    leads = list(
        leads_collection.find(query).sort("_id", -1)
    )

    pipeline_statuses = [
        "New",
        "Contacted",
        "Qualified",
        "Converted",
        "Lost"
    ]

    return render_template(
        "lead_pipeline.html",
        leads=leads,
        pipeline_statuses=pipeline_statuses
    )

@app.route("/followups")
@login_required
def view_followups():

    query = {}

    # Salespersons see only their assigned leads
    if current_user.role != "Admin":
        query["assigned_to"] = current_user.id

    # Get leads that have a scheduled follow-up
    query["next_followup_date"] = {
        "$ne": None,
        "$exists": True
    }

    followups = list(
        leads_collection.find(query).sort([
            ("next_followup_date", 1),
            ("next_followup_time", 1)
        ])
    )

    today = datetime.now().strftime("%Y-%m-%d")

    return render_template(
        "followups.html",
        followups=followups,
        today=today
    )

@app.route("/lead/<lead_id>/update-followup", methods=["POST"])
@login_required
def update_followup(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_followups"))

    lead = leads_collection.find_one({
        "_id": ObjectId(lead_id)
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_followups"))

    # Check access permissions
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_followups"))

    followup_date = request.form.get("next_followup_date", "").strip()
    followup_time = request.form.get("next_followup_time", "").strip()

    # Validate date
    if followup_date:
        try:
            datetime.strptime(followup_date, "%Y-%m-%d")
        except ValueError:
            flash("Invalid follow-up date.", "error")
            return redirect(url_for("view_followups"))

    # Validate time
    if followup_time:
        try:
            datetime.strptime(followup_time, "%H:%M")
        except ValueError:
            flash("Invalid follow-up time.", "error")
            return redirect(url_for("view_followups"))

    leads_collection.update_one(
        {"_id": ObjectId(lead_id)},
        {"$set": {
            "next_followup_date": followup_date or None,
            "next_followup_time": followup_time or None
        }}
    )

    flash("Follow-up schedule updated successfully!", "success")

    return redirect(url_for("view_followups"))

@app.route("/lead/<lead_id>/update-status", methods=["POST"])
@login_required
def update_lead_status(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("lead_pipeline"))

    lead = leads_collection.find_one({
        "_id": ObjectId(lead_id)
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("lead_pipeline"))

    # Check access permissions
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("lead_pipeline"))

    new_status = request.form.get("status", "").strip()

    allowed_statuses = [
        "New",
        "Contacted",
        "Qualified",
        "Converted",
        "Lost"
    ]

    if new_status not in allowed_statuses:
        flash("Invalid lead status.", "error")
        return redirect(url_for("lead_pipeline"))

    leads_collection.update_one(
        {"_id": ObjectId(lead_id)},
        {"$set": {"status": new_status}}
    )

    flash("Lead status updated successfully!", "success")

    return redirect(url_for("lead_pipeline"))

@app.route("/contacts")
@login_required
def contacts():
    all_contacts = list(
        contacts_collection.find().sort("_id", -1)
    )

    return render_template(
        "contacts.html",
        contacts=all_contacts
    )
@app.route("/opportunities")
@login_required
def opportunities():
    all_opportunities = list(
        opportunities_collection.find().sort("_id", -1)
    )

    return render_template(
        "opportunities.html",
        opportunities=all_opportunities
    )
@app.route("/tasks")
@login_required
def tasks():
    all_tasks = list(tasks_collection.find().sort("_id", -1))
    return render_template("tasks.html", tasks=all_tasks)
@app.route("/add-task", methods=["GET", "POST"])
@login_required
def add_task():
    if request.method == "POST":
        task = {
            "title": request.form.get("title", "").strip(),
            "description": request.form.get("description", "").strip(),
            "related_to": request.form.get("related_to", "").strip(),
            "due_date": request.form.get("due_date", ""),
            "priority": request.form.get("priority", "Medium"),
            "status": request.form.get("status", "Pending")
        }

        tasks_collection.insert_one(task)

        flash("Task added successfully!", "success")
        return redirect(url_for("tasks"))

    return render_template("add_task.html")
@app.route("/add-opportunity", methods=["GET", "POST"])
@login_required
def add_opportunity():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        company = request.form.get("company", "").strip()
        amount = request.form.get("amount", "").strip()
        stage = request.form.get("stage", "").strip()
        close_date = request.form.get("close_date", "").strip()

        if not all([name, company, amount, stage, close_date]):
            flash("Please fill in all fields.", "error")
            return redirect(url_for("add_opportunity"))

        try:
            amount = float(amount)
            if amount < 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid deal amount.", "error")
            return redirect(url_for("add_opportunity"))

        allowed_stages = [
            "Prospecting",
            "Qualification",
            "Proposal",
            "Negotiation",
            "Closed Won",
            "Closed Lost"
        ]

        if stage not in allowed_stages:
            flash("Invalid sales stage.", "error")
            return redirect(url_for("add_opportunity"))

        opportunity = {
            "name": name,
            "company": company,
            "amount": amount,
            "stage": stage,
            "close_date": close_date
        }

        opportunities_collection.insert_one(opportunity)

        flash("Opportunity added successfully!", "success")
        return redirect(url_for("opportunities"))

    return render_template("add_opportunity.html")
@app.route("/add-contact", methods=["GET", "POST"])
@login_required
def add_contact():
    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        company = request.form.get("company", "").strip()

        if not all([name, email, phone, company]):
            flash("Please fill in all fields.", "error")
            return redirect(url_for("add_contact"))

        contact = {
            "name": name,
            "email": email,
            "phone": phone,
            "company": company
        }

        contacts_collection.insert_one(contact)

        flash("Contact added successfully!", "success")
        return redirect(url_for("contacts"))

    return render_template("add_contact.html")

@app.route("/edit-task/<task_id>", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = tasks_collection.find_one({"_id": ObjectId(task_id)})

    if not task:
        flash("Task not found!", "error")
        return redirect(url_for("tasks"))

    if request.method == "POST":
        updated_task = {
            "title": request.form.get("title", "").strip(),
            "description": request.form.get("description", "").strip(),
            "related_to": request.form.get("related_to", "").strip(),
            "due_date": request.form.get("due_date", ""),
            "priority": request.form.get("priority", "Medium"),
            "status": request.form.get("status", "Pending")
        }

        tasks_collection.update_one(
            {"_id": ObjectId(task_id)},
            {"$set": updated_task}
        )

        flash("Task updated successfully!", "success")
        return redirect(url_for("tasks"))

    return render_template("edit_task.html", task=task)

@app.route("/delete-task/<task_id>", methods=["POST"])
@login_required
def delete_task(task_id):
    tasks_collection.delete_one({"_id": ObjectId(task_id)})

    flash("Task deleted successfully!", "success")
    return redirect(url_for("tasks"))



@app.route("/reports")
@admin_required
def reports():
    from datetime import date

    # Lead statistics
    total_leads = leads_collection.count_documents({})
    new_leads = leads_collection.count_documents({"status": "New"})
    converted_leads = leads_collection.count_documents({"status": "Converted"})
    lost_leads = leads_collection.count_documents({"status": "Lost"})

    # Contact statistics
    total_contacts = contacts_collection.count_documents({})

    # Opportunity statistics
    total_opportunities = opportunities_collection.count_documents({})

    pipeline_value = 0
    won_value = 0

    stages = [
        "Prospecting",
        "Qualification",
        "Proposal",
        "Negotiation",
        "Closed Won",
        "Closed Lost"
    ]
        # Advanced Analytics: Conversion Analysis
    conversion_rate = (
        round((converted_leads / total_leads) * 100, 2)
        if total_leads > 0 else 0
    )

    lead_statuses = [
        "New", "Contacted", "Qualified", "Converted", "Lost"
    ]

    lead_status_data = [
        leads_collection.count_documents({"status": status})
        for status in lead_statuses
    ]

    # Advanced Analytics: Monthly Lead Trends
    from datetime import timedelta

    today = datetime.now()
    monthly_lead_labels = []
    monthly_lead_data = []

    for offset in range(5, -1, -1):

        month_index = today.year * 12 + today.month - 1 - offset
        year = month_index // 12
        month = month_index % 12 + 1

        month_start = datetime(year, month, 1)

        if month == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, month + 1, 1)

        monthly_count = leads_collection.count_documents({
            "created_at": {
                "$gte": month_start,
                "$lt": next_month
            }
        })

        monthly_lead_labels.append(month_start.strftime("%b %Y"))
        monthly_lead_data.append(monthly_count)

    # Advanced Analytics: Salesperson Performance
    salesperson_performance = []

    salespeople_list = users_collection.find({
        "role": "Salesperson"
    })

    for salesperson in salespeople_list:

        salesperson_id = str(salesperson["_id"])

        assigned_count = leads_collection.count_documents({
            "assigned_to": salesperson_id
        })

        converted_count = leads_collection.count_documents({
            "assigned_to": salesperson_id,
            "status": "Converted"
        })

        salesperson_rate = (
            round((converted_count / assigned_count) * 100, 2)
            if assigned_count > 0 else 0
        )

        salesperson_performance.append({
            "username": salesperson["username"],
            "total_leads": assigned_count,
            "converted_leads": converted_count,
            "conversion_rate": salesperson_rate
        })

    stage_values = {stage: 0 for stage in stages}

    for opportunity in opportunities_collection.find():
        amount = float(opportunity.get("amount", 0) or 0)
        stage = opportunity.get("stage", "")

        if stage not in ["Closed Won", "Closed Lost"]:
            pipeline_value += amount

        if stage == "Closed Won":
            won_value += amount

        if stage in stage_values:
            stage_values[stage] += amount

    # Task statistics
    pending_tasks = tasks_collection.count_documents({"status": "Pending"})
    in_progress_tasks = tasks_collection.count_documents({"status": "In Progress"})
    completed_tasks = tasks_collection.count_documents({"status": "Completed"})

    overdue_tasks = tasks_collection.count_documents({
        "due_date": {"$lt": date.today().isoformat(), "$ne": ""},
        "status": {"$ne": "Completed"}
    })

    return render_template(
        "reports.html",
        total_leads=total_leads,
        new_leads=new_leads,
        converted_leads=converted_leads,
        lost_leads=lost_leads,
        total_contacts=total_contacts,
        total_opportunities=total_opportunities,
        pipeline_value=round(pipeline_value, 2),
        won_value=round(won_value, 2),
        pending_tasks=pending_tasks,
        in_progress_tasks=in_progress_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,

        # Chart data
        lead_chart_data=[new_leads, converted_leads, lost_leads],
        opportunity_chart_labels=list(stage_values.keys()),
        opportunity_chart_data=list(stage_values.values()),
        task_chart_data=[
            pending_tasks,
            in_progress_tasks,
            completed_tasks
        ],
                # Advanced Analytics Data
        conversion_rate=conversion_rate,
        lead_status_labels=lead_statuses,
        lead_status_data=lead_status_data,
        monthly_lead_labels=monthly_lead_labels,
        monthly_lead_data=monthly_lead_data,
        salesperson_performance=salesperson_performance
    )




@app.route("/edit-contact/<contact_id>", methods=["GET", "POST"])
@login_required
def edit_contact(contact_id):

    if not ObjectId.is_valid(contact_id):
        return redirect(url_for("contacts"))

    contact = contacts_collection.find_one({
        "_id": ObjectId(contact_id)
    })

    if contact is None:
        return redirect(url_for("contacts"))

    if request.method == "POST":

        updated_data = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "company": request.form.get("company", "").strip()
        }

        if not all(updated_data.values()):
            flash("Please fill in all fields.", "error")
            return render_template(
                "edit_contact.html",
                contact=contact
            )

        contacts_collection.update_one(
            {"_id": ObjectId(contact_id)},
            {"$set": updated_data}
        )

        flash("Contact updated successfully!", "success")
        return redirect(url_for("contacts"))

    return render_template(
        "edit_contact.html",
        contact=contact
    )
@app.route("/edit-opportunity/<opportunity_id>", methods=["GET", "POST"])
@login_required
def edit_opportunity(opportunity_id):

    if not ObjectId.is_valid(opportunity_id):
        flash("Invalid opportunity ID.", "error")
        return redirect(url_for("opportunities"))

    opportunity = opportunities_collection.find_one({
        "_id": ObjectId(opportunity_id)
    })

    if opportunity is None:
        flash("Opportunity not found.", "error")
        return redirect(url_for("opportunities"))

    if request.method == "POST":

        updated_data = {
            "name": request.form.get("name", "").strip(),
            "company": request.form.get("company", "").strip(),
            "amount": request.form.get("amount", "").strip(),
            "stage": request.form.get("stage", "").strip(),
            "close_date": request.form.get("close_date", "").strip()
        }

        if not all(updated_data.values()):
            flash("Please fill in all fields.", "error")
            return render_template(
                "edit_opportunity.html",
                opportunity=opportunity
            )

        try:
            updated_data["amount"] = float(updated_data["amount"])
            if updated_data["amount"] < 0:
                raise ValueError
        except ValueError:
            flash("Enter a valid deal amount.", "error")
            return render_template(
                "edit_opportunity.html",
                opportunity=opportunity
            )

        allowed_stages = [
            "Prospecting", "Qualification", "Proposal",
            "Negotiation", "Closed Won", "Closed Lost"
        ]

        if updated_data["stage"] not in allowed_stages:
            flash("Invalid sales stage.", "error")
            return render_template(
                "edit_opportunity.html",
                opportunity=opportunity
            )

        opportunities_collection.update_one(
            {"_id": ObjectId(opportunity_id)},
            {"$set": updated_data}
        )

        flash("Opportunity updated successfully!", "success")
        return redirect(url_for("opportunities"))

    return render_template(
        "edit_opportunity.html",
        opportunity=opportunity
    )


@app.route("/delete-opportunity/<opportunity_id>", methods=["POST"])
@login_required
def delete_opportunity(opportunity_id):

    if not ObjectId.is_valid(opportunity_id):
        flash("Invalid opportunity ID.", "error")
        return redirect(url_for("opportunities"))

    result = opportunities_collection.delete_one({
        "_id": ObjectId(opportunity_id)
    })

    if result.deleted_count == 1:
        flash("Opportunity deleted successfully!", "success")
    else:
        flash("Opportunity not found.", "error")

    return redirect(url_for("opportunities"))
@app.route("/delete-contact/<contact_id>", methods=["POST"])
@login_required
def delete_contact(contact_id):

    if not ObjectId.is_valid(contact_id):
        flash("Invalid contact ID.", "error")
        return redirect(url_for("contacts"))

    result = contacts_collection.delete_one({
        "_id": ObjectId(contact_id)
    })

    if result.deleted_count == 1:
        flash("Contact deleted successfully!", "success")
    else:
        flash("Contact not found.", "error")

    return redirect(url_for("contacts"))   


    
     
# -------------------------
# EDIT LEAD
# -------------------------


@app.route("/edit-lead/<lead_id>", methods=["GET", "POST"])
@login_required
def edit_lead(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one(
        {"_id": ObjectId(lead_id)}
    )

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Check lead ownership
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied! You can only edit your assigned leads.", "error")
        return redirect(url_for("view_leads"))

    if request.method == "POST":

        updated_data = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "company": request.form.get("company", "").strip(),
            "status": request.form.get("status", "New")
        }

        if not all(updated_data.values()):
            flash("Please fill in all fields.", "error")
            return render_template(
                "edit_lead.html",
                lead=lead
            )

        allowed_statuses = [
            "New", "Contacted", "Qualified",
            "Converted", "Lost"
        ]

        if updated_data["status"] not in allowed_statuses:
            flash("Invalid lead status.", "error")
            return render_template(
                "edit_lead.html",
                lead=lead
            )

        leads_collection.update_one(
            {"_id": ObjectId(lead_id)},
            {"$set": updated_data}
        )

        flash("Lead updated successfully!", "success")

        return redirect(url_for("view_leads"))

    activities = list(
    activities_collection.find({
        "lead_id": ObjectId(lead_id)
    }).sort("created_at", -1)
)

    return render_template(
        "edit_lead.html",
        lead=lead,
        activities=activities
)


@app.route("/lead/<lead_id>/add-activity", methods=["POST"])
@login_required
def add_lead_activity(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one({
        "_id": ObjectId(lead_id)
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Check lead ownership
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied! You can only update your assigned leads.", "error")
        return redirect(url_for("view_leads"))

    activity_type = request.form.get("activity_type", "").strip()
    description = request.form.get("description", "").strip()

    allowed_types = ["Call", "Email", "Meeting", "Note"]

    if activity_type not in allowed_types:
        flash("Invalid activity type.", "error")
        return redirect(url_for("edit_lead", lead_id=lead_id))

    if not description:
        flash("Please enter an activity description.", "error")
        return redirect(url_for("edit_lead", lead_id=lead_id))

    activity = {
        "lead_id": ObjectId(lead_id),
        "activity_type": activity_type,
        "description": description,
        "created_by": current_user.username,
        "created_at": datetime.now()
    }

    activities_collection.insert_one(activity)

    flash("Follow-up activity added successfully!", "success")

    return redirect(url_for("edit_lead", lead_id=lead_id))

@app.route("/lead/<lead_id>/history")
@login_required
def lead_followup_history(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one({
        "_id": ObjectId(lead_id)
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Admin can view all leads.
    # Salespersons can view only their assigned leads.
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_leads"))

    activities = list(
        activities_collection.find({
            "lead_id": ObjectId(lead_id)
        }).sort("created_at", -1)
    )

    comments = list(
        comments_collection.find({
            "lead_id": ObjectId(lead_id)
        }).sort("created_at", -1)
    )

    return render_template(
        "lead_history.html",
        lead=lead,
        activities=activities,
        comments=comments
    )

@app.route("/lead/<lead_id>/add-comment", methods=["POST"])
@login_required
def add_lead_comment(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one({
        "_id": ObjectId(lead_id)
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Only Admin and assigned Salesperson can comment.
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_leads"))

    message = request.form.get("message", "").strip()

    if not message:
        flash("Please enter a comment.", "error")
        return redirect(url_for("lead_followup_history", lead_id=lead_id))

    comment = {
    "lead_id": ObjectId(lead_id),
    "author": current_user.username,
    "author_id": current_user.id,
    "message": message,
    "created_at": datetime.now()
}

    comments_collection.insert_one(comment)

    # Create notifications for the other party.
    if current_user.role == "Admin":

        salesperson_id = lead.get("assigned_to")

        if salesperson_id:
            notifications_collection.insert_one({
                "recipient_id": salesperson_id,
                "lead_id": ObjectId(lead_id),
                "message": f"Admin {current_user.username} commented on your lead: {lead.get('name', 'Lead')}",
                "created_at": datetime.now(),
                "is_read": False
            })

    else:

        admins = users_collection.find({
            "role": "Admin"
        })

        for admin in admins:
            notifications_collection.insert_one({
                "recipient_id": str(admin["_id"]),
                "lead_id": ObjectId(lead_id),
                "message": f"Salesperson {current_user.username} commented on a lead: {lead.get('name', 'Lead')}",
                "created_at": datetime.now(),
                "is_read": False
            })

    flash("Comment added successfully!", "success")

    return redirect(url_for("lead_followup_history", lead_id=lead_id))

@app.route("/comment/<comment_id>/like", methods=["POST"])
@login_required
def toggle_comment_like(comment_id):

    if not ObjectId.is_valid(comment_id):
        flash("Invalid comment ID.", "error")
        return redirect(url_for("view_leads"))

    comment = comments_collection.find_one({
        "_id": ObjectId(comment_id)
    })

    if comment is None:
        flash("Comment not found.", "error")
        return redirect(url_for("view_leads"))

    # Find the lead connected to this comment
    lead = leads_collection.find_one({
        "_id": comment["lead_id"]
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Only Admin and assigned Salesperson can like
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_leads"))

    user_id = current_user.id

    # Add likes field if it doesn't exist
    comments_collection.update_one(
        {"_id": ObjectId(comment_id)},
        {"$setOnInsert": {"likes": []}},
        upsert=False
    )

    comment = comments_collection.find_one({
        "_id": ObjectId(comment_id)
    })

    likes = comment.get("likes", [])

    if user_id in likes:
        comments_collection.update_one(
            {"_id": ObjectId(comment_id)},
            {"$pull": {"likes": user_id}}
        )
    else:
        comments_collection.update_one(
            {"_id": ObjectId(comment_id)},
            {"$addToSet": {"likes": user_id}}
        )

    return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))


@app.route("/comment/<comment_id>/edit", methods=["POST"])
@login_required
def edit_comment(comment_id):

    if not ObjectId.is_valid(comment_id):
        flash("Invalid comment ID.", "error")
        return redirect(url_for("view_leads"))

    comment = comments_collection.find_one({
        "_id": ObjectId(comment_id)
    })

    if comment is None:
        flash("Comment not found.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one({
        "_id": comment["lead_id"]
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Check lead access
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_leads"))

    # Only comment owner can edit
    if comment.get("author_id") != current_user.id:
        flash("You can only edit your own comments.", "error")
        return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))

    new_message = request.form.get("message", "").strip()

    if not new_message:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))

    comments_collection.update_one(
        {"_id": ObjectId(comment_id)},
        {"$set": {
            "message": new_message,
            "updated_at": datetime.now()
        }}
    )

    flash("Comment updated successfully!", "success")

    return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))

@app.route("/comment/<comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id):

    if not ObjectId.is_valid(comment_id):
        flash("Invalid comment ID.", "error")
        return redirect(url_for("view_leads"))

    comment = comments_collection.find_one({
        "_id": ObjectId(comment_id)
    })

    if comment is None:
        flash("Comment not found.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one({
        "_id": comment["lead_id"]
    })

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Check lead access
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied!", "error")
        return redirect(url_for("view_leads"))

    # Owner or Admin can delete
    if current_user.role != "Admin" and comment.get("author_id") != current_user.id:
        flash("You can only delete your own comments.", "error")
        return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))

    comments_collection.delete_one({
        "_id": ObjectId(comment_id)
    })

    flash("Comment deleted successfully!", "success")

    return redirect(url_for("lead_followup_history", lead_id=str(comment["lead_id"])))

@app.route("/notifications")
@login_required
def view_notifications():

    notifications = list(
        notifications_collection.find({
            "recipient_id": current_user.id
        }).sort("created_at", -1)
    )

    unread_count = notifications_collection.count_documents({
        "recipient_id": current_user.id,
        "is_read": False
    })

    return render_template(
        "notifications.html",
        notifications=notifications,
        unread_count=unread_count
    )


@app.route("/notifications/read/<notification_id>", methods=["POST"])
@login_required
def mark_notification_read(notification_id):

    if not ObjectId.is_valid(notification_id):
        flash("Invalid notification ID.", "error")
        return redirect(url_for("view_notifications"))

    notifications_collection.update_one(
        {
            "_id": ObjectId(notification_id),
            "recipient_id": current_user.id
        },
        {
            "$set": {"is_read": True}
        }
    )

    return redirect(url_for("view_notifications"))



# -------------------------
# DELETE LEAD
# -------------------------


@app.route("/delete-lead/<lead_id>", methods=["POST"])
@login_required
def delete_lead(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    lead = leads_collection.find_one(
        {"_id": ObjectId(lead_id)}
    )

    if lead is None:
        flash("Lead not found.", "error")
        return redirect(url_for("view_leads"))

    # Check lead ownership
    if current_user.role != "Admin" and lead.get("assigned_to") != current_user.id:
        flash("Access denied! You can only delete your assigned leads.", "error")
        return redirect(url_for("view_leads"))

    result = leads_collection.delete_one(
        {"_id": ObjectId(lead_id)}
    )

    if result.deleted_count == 1:
        flash("Lead deleted successfully!", "success")
    else:
        flash("Lead could not be deleted.", "error")

    return redirect(url_for("view_leads"))


@app.route("/reassign-lead/<lead_id>", methods=["POST"])
@admin_required
def reassign_lead(lead_id):

    if not ObjectId.is_valid(lead_id):
        flash("Invalid lead ID.", "error")
        return redirect(url_for("view_leads"))

    assigned_to = request.form.get("assigned_to", "")

    if not ObjectId.is_valid(assigned_to):
        flash("Please select a valid Salesperson.", "error")
        return redirect(url_for("view_leads"))

    selected_user = users_collection.find_one({
        "_id": ObjectId(assigned_to),
        "role": "Salesperson"
    })

    if selected_user is None:
        flash("Selected Salesperson does not exist.", "error")
        return redirect(url_for("view_leads"))

    result = leads_collection.update_one(
        {"_id": ObjectId(lead_id)},
        {
            "$set": {
                "assigned_to": str(selected_user["_id"])
            }
        }
    )

    if result.matched_count == 1:
        flash("Lead reassigned successfully!", "success")
    else:
        flash("Lead not found.", "error")

    return redirect(url_for("view_leads"))


@app.route("/users")
@admin_required
def view_users():

    users = list(
        users_collection.find(
            {},
            {"password": 0}
        ).sort("_id", -1)
    )

    return render_template(
        "users.html",
        users=users
    )

@app.route("/salesperson/<user_id>/workspace")
@admin_required
def salesperson_workspace(user_id):

    if not ObjectId.is_valid(user_id):
        flash("Invalid salesperson ID.", "error")
        return redirect(url_for("view_users"))

    salesperson = users_collection.find_one({
        "_id": ObjectId(user_id),
        "role": "Salesperson"
    })

    if salesperson is None:
        flash("Salesperson not found.", "error")
        return redirect(url_for("view_users"))

    leads = list(
        leads_collection.find({
            "assigned_to": str(salesperson["_id"])
        }).sort("_id", -1)
    )

    return render_template(
        "salesperson_workspace.html",
        salesperson=salesperson,
        leads=leads
    )


@app.route("/toggle-user-status/<user_id>", methods=["POST"])
@admin_required
def toggle_user_status(user_id):

    if not ObjectId.is_valid(user_id):
        flash("Invalid user ID.", "error")
        return redirect(url_for("view_users"))

    user = users_collection.find_one({
        "_id": ObjectId(user_id)
    })

    if user is None:
        flash("User not found.", "error")
        return redirect(url_for("view_users"))

    if user.get("role") != "Salesperson":
        flash("Only Salesperson accounts can be deactivated.", "error")
        return redirect(url_for("view_users"))

    current_status = user.get("is_active", True)
    new_status = not current_status

    users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"is_active": new_status}}
    )

    if new_status:
        flash("Salesperson account activated successfully!", "success")
    else:
        flash("Salesperson account deactivated successfully!", "success")

    return redirect(url_for("view_users"))


# -------------------------
# RUN APPLICATION
# -------------------------

if __name__ == "__main__":
    app.run(debug=True)
