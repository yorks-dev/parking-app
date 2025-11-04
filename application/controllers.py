from os import abort
import re
from datetime import datetime, timedelta

from flask import render_template, request, redirect, session, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from application.models import *
from flask import current_app as app

from flask import jsonify
from sqlalchemy import func

@app.context_processor
def inject_now():
    return { 'now': datetime.now }

@app.route("/")
@app.route("/login", methods=["GET", "POST"])
def login():

    # IF user logged in and goes to root they get redirected to the dash
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("dashboard_admin"))
        else:
            return redirect(url_for("dashboard_user"))

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        email_regex = r"[^@]+@[^@]+\.[^@]+"
        if not re.match(email_regex, username):
            return render_template(
                "login.html",
                username=username,
                password=password,
                username_error=True,
                error_message="Not a valid email address.",
            )
        # uses index on username
        user = User.query.filter_by(username=username).first()
        if not user:
            return render_template("signup.html", username=username, new_user=True)
        if user and user.check_password(password):
            login_user(user=user)
            if user.is_admin:
                return redirect(url_for("dashboard_admin"))
            else:
                return redirect(url_for("dashboard_user"))
        else:
            return render_template("login.html", login_failed=True)

    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        fullname = request.form["fullname"]
        zip_code = request.form["zip_code"]
        dob = request.form["dob"]

        email_regex = r"[^@]+@[^@]+\.[^@]+"
        if not re.match(email_regex, username):
            return render_template(
                "signup.html",
                username=username,
                password=password,
                fullname=fullname,
                zip_code=zip_code,
                dob=dob,
                username_error=True,
                error_message="Not a valid email address.",
            )

        # uses index on username
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return render_template(
                "signup.html",
                username=username,
                password=password,
                fullname=fullname,
                zip_code=zip_code,
                dob=dob,
                username_error=True,
                error_message="Username already exists.",
            )

        # Create a new user
        new_user = User()
        new_user.username, new_user.fullname, new_user.zip_code, new_user.dob = (
            username,
            fullname,
            zip_code,
            datetime.strptime(dob, "%Y-%m-%d").date(),
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        # Send user to login
        return render_template("login.html", signup_success=True)

    return render_template("signup.html")


@app.route("/logout", methods=["GET"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))




from sqlalchemy import and_
from flask import request, render_template, redirect, url_for
# from yourapp.models import ParkingLot

@app.route("/dashboard_admin", methods=["GET"])
@login_required
def dashboard_admin():
    if not current_user.is_admin:
        return redirect(url_for("dashboard_user"))

    # Read search params
    q_state  = (request.args.get("q_state") or "").strip()
    q_city   = (request.args.get("q_city") or "").strip()
    q_zip    = (request.args.get("q_zip") or "").strip()
    q_street = (request.args.get("q_street") or "").strip()

    # Count all active lots (for the "no lots exist" state)
    total_active_lots = ParkingLot.query.filter(ParkingLot.is_active.is_(True)).count()

    # are we searching (any field filled)
    search_active = bool(q_state or q_city or q_zip or q_street)

    # Base query: only active lots
    base = ParkingLot.query.filter(ParkingLot.is_active.is_(True))

    # If both required fields present, do index-friendly search. here only state is compulsory.
    if q_state:
        query = base.filter(
            ParkingLot.state == q_state
        )
        if q_city:
            query = query.filter(ParkingLot.city  == q_city)

            # ZIP exact (PIN)
            if q_zip:
                query = query.filter(ParkingLot.zip_code == q_zip)

            # Street starts with searching
            if q_street:
                query = query.filter(ParkingLot.street_name.like(f"{q_street}%"))

        parking_lots = query.order_by(ParkingLot.id.desc()).all()
    else:
        # Not a valid search so we show all
        parking_lots = base.order_by(ParkingLot.id.desc()).all()

    lot_deletion_success_msg = request.args.get("lot_deletion_success_msg")
    lot_deletion_error_msg   = request.args.get("lot_deletion_error_msg")

    return render_template(
        "dashboard_admin.html",
        user=current_user,
        parking_lots=parking_lots,
        total_active_lots=total_active_lots,
        search_active=search_active,
        lot_deletion_success_msg=lot_deletion_success_msg,
        lot_deletion_error_msg=lot_deletion_error_msg,
    )


# adding parking lot and its spots
@app.route("/admin/parking_lot/add", methods=["POST"])
@login_required
def add_parking_lot():
    if not current_user.is_admin:
        return "Unauthorized", 403
    parking_lot = ParkingLot()

    parking_lot.prime_location_name = request.form["prime_location_name"]
    parking_lot.street_name = request.form["street_name"]
    parking_lot.city = request.form["city"]
    parking_lot.state = request.form["state"]
    parking_lot.zip_code = request.form["zip_code"]
    parking_lot.price = float(request.form["price"])
    parking_lot.maximum_number_of_spots = int(request.form["max_spots"])

    db.session.add(parking_lot)
    db.session.flush()  # This forces SQLAlchemy to write to the DB and assign parking_lot.id

    for i in range(1, parking_lot.maximum_number_of_spots + 1):
        new_parking_spot = ParkingSpot()
        new_parking_spot.status = "A"
        new_parking_spot.parking_lot_id = parking_lot.id

        db.session.add(new_parking_spot)

    db.session.commit()

    return redirect(url_for("dashboard_admin"))


# Editing parking LOT and also its spots
@app.route("/admin/parking_lot/edit/<int:parking_lot_id>", methods=["GET", "POST"])
@login_required
def edit_parking_lot(parking_lot_id):
    if not current_user.is_admin:
        return "Unauthorized", 403
    

    # uses index on primary key id
    parking_lot = ParkingLot.query.get_or_404(
        parking_lot_id
    )  # default index as on primary key

    if parking_lot.is_active == False:
        return "Can't edit already deleted lot", 403

    if request.method == "POST":
        current_max_spot = int(parking_lot.maximum_number_of_spots)
        new_max_spot = int(request.form["maximum_number_of_spots"])
        # uses composite index on (parking_lot_id, status)
        occupied_spots = ParkingSpot.query.filter_by(parking_lot_id=parking_lot.id, status="O", is_active=True).all()


        # we cant shrink if new_max is less than occupied
        if new_max_spot < len(occupied_spots):
            return render_template(
                "edit_parking_lot.html",
                max_spots_error="Cannot shrink below occupied spots",
                parking_lot=parking_lot,
            )

        # Add new spots if needed
        if new_max_spot > current_max_spot:
            for _ in range(new_max_spot - current_max_spot):
                new_parking_spot = ParkingSpot()
                parking_lot.parking_spots.append(new_parking_spot)
        # Remove excess spots if shrinking
        elif new_max_spot < current_max_spot:
            # removable_spots = [
            #     spot for spot in parking_lot.parking_spots if spot.status == "A"
            # ]
            removable_spots = ParkingSpot.query.filter_by(parking_lot_id=parking_lot.id, status="A", is_active=True).all()

            # removing from the start
            to_remove = removable_spots[: current_max_spot - new_max_spot]
            for spot in to_remove:
                spot.is_active = False
                # db.session.delete(spot)

        parking_lot.maximum_number_of_spots = new_max_spot

        parking_lot.prime_location_name = request.form["prime_location_name"]
        parking_lot.street_name = request.form["street_name"]
        parking_lot.city = request.form["city"]
        parking_lot.state = request.form["state"]
        parking_lot.zip_code = request.form["zip_code"]
        parking_lot.price = float(request.form["price"])

        db.session.commit()
        return redirect(url_for("dashboard_admin"))

    else:
        return render_template("edit_parking_lot.html", parking_lot=parking_lot)


@app.route("/admin/parking_lot/delete/<int:parking_lot_id>", methods=["POST"])
@login_required
def delete_parking_lot(parking_lot_id):

    if not current_user.is_admin:
        return "Unauthorized", 403

    # uses index on primary key id
    parking_lot = ParkingLot.query.get_or_404(parking_lot_id)  # default index
    if parking_lot.is_active == False:
        return "Can't Delete already deleted lot", 403
    occupied_spots = [spot for spot in parking_lot.parking_spots if spot.status == "O"]
    if len(occupied_spots) > 0:
        return redirect(
            url_for(
                "dashboard_admin",
                lot_deletion_error_msg="Cannot delete parking lot. with occupied spots.",
            )
        )

    # db.session.delete(parking_lot)

    parking_lot.is_active = False
    for parking_spot in parking_lot.parking_spots:
        parking_spot.is_active=False

    db.session.commit()
    
    return redirect(
        url_for(
            "dashboard_admin", lot_deletion_success_msg="Lot Deleted successfully !!"
        )
    )


@app.route("/admin/parking_lot/view/<int:parking_lot_id>", methods=["GET"])
@login_required
def view_parking_lot(parking_lot_id):
    if not current_user.is_admin:
        return "Unauthorized", 403

    # uses index on primary key id
    parking_lot = ParkingLot.query.filter_by(id=parking_lot_id).first_or_404()
    if parking_lot.is_active == False:
        return "Can't view already deleted lot", 403

    deletion_success_msg = request.args.get("deletion_success_msg")
    deletion_error_msg = request.args.get("deletion_error_msg")

    return render_template(
        "view_parking_lot.html",
        parking_lot=parking_lot,
        deletion_success_msg=deletion_success_msg,
        deletion_error_msg=deletion_error_msg,
    )


@app.route(
    "/admin/parking_spot/view/<int:parking_spot_id>",
    methods=["GET"],
)
@login_required
def view_parking_spot(parking_spot_id):
    if not current_user.is_admin:
        return "Unauthorized", 403

    # uses index on primary key id
    parking_spot = ParkingSpot.query.get_or_404(parking_spot_id)  # default index
    if parking_spot.is_active == False:
        return "Can't view already deleted spot", 403
    parking_lot = parking_spot.parking_lot
    current_reservation = parking_spot.current_reservation
    return render_template(
        "view_parking_spot.html", parking_spot=parking_spot, parking_lot=parking_lot, current_reservation=current_reservation
    )


## TODO DELETE SPOT
@app.route("/admin/delete/parking_spot/<int:parking_spot_id>", methods=["POST"])
def delete_parking_spot(parking_spot_id):
    if not current_user.is_admin:
        return "Unauthorized", 403

    # uses index on primary key id
    parking_spot = ParkingSpot.query.get_or_404(parking_spot_id)  # default index
    if parking_spot.is_active == False:
        return "Can't Delete already deleted spot", 403
    
    parking_lot = parking_spot.parking_lot

    if parking_spot.status.upper() == "A":
        # db.session.delete(parking_spot)
        parking_spot.is_active = False
        parking_lot.maximum_number_of_spots -= 1

        if parking_lot.maximum_number_of_spots == 0:
            return redirect(url_for('delete_parking_lot', parking_lot_id=parking_lot.id))
        
        db.session.commit()

        return redirect(
            url_for(
                "view_parking_lot",
                parking_lot_id=parking_lot.id,
                deletion_success_msg="Spot successfully Deleted",
            )
        )
    ## In case trying to delete spot that is occupied
    else:
        return redirect(
            url_for(
                "view_parking_lot",
                parking_lot_id=parking_lot.id,
                deletion_error_msg="Spot Occupied !! Can Not Delete.",
            )
        )


## View users
@app.route("/admin/view_users", methods=["GET"])
@login_required
def view_users():
    if not current_user.is_admin:
        return "Unauthorized", 403

    # uses index on is_admin
    # fetch all the users
    all_users = User.query.filter_by(is_admin=False).all()

    # For now we sorted based on num reserv but later we sort on revenue
    all_users = sorted(all_users, key=lambda user: len(user.reservations), reverse=True)
    return render_template("view_users.html", all_users=all_users)


@app.route("/admin/view/user/<int:user_id>", methods=["GET"])
@login_required
def view_user_details(user_id):
    if not current_user.is_admin:
        return "Unauthorized", 403
    # uses index on primary key id
    user = User.query.get_or_404(user_id)
    print(user.reservations)
    return render_template("view_user_details.html", user=user)


@app.route("/admin/parking_summery", methods=["GET"])
@login_required
def parking_summery():
    if not current_user.is_admin:
        return "Unauthorized", 403

    reservations = ReserveParkingSpot.query.order_by(ReserveParkingSpot.parking_time_stamp.desc()).all()
    return render_template("admin_parking_summery.html", reservations=reservations)

@app.route("/admin/admin_refined_search", methods=["GET", "POST"])
@login_required
def admin_refined_search():
    if not current_user.is_admin:
        return "Unauthorized", 403

    error_message = None

    if request.method == 'POST':
        search_type = request.form.get('search_type')
        search_id   = request.form.get('search_id')

        if search_type == 'lot':
            parking_lot = ParkingLot.query.get(search_id)
            if parking_lot is None:
                error_message = f"No parking lot found with ID {search_id}"
            else:
                return redirect(url_for('view_parking_lot', parking_lot_id=search_id))
        else:
            parking_spot = ParkingSpot.query.get(search_id)
            if parking_spot is None:
                error_message = f"No parking spot found with ID {search_id}"
            else:
                return redirect(url_for(
                    'view_parking_spot',
                    parking_spot_id=search_id
                ))

    return render_template(
        "admin_refined_search.html",
        error_message=error_message
    )




# --------- USER routes ------------ #

@app.route("/user/dashboard")
@login_required
def dashboard_user():
    if current_user.is_admin:
        return "Unauthorized", 403
    
    sorted_reservations = ReserveParkingSpot.query.filter_by(user_id=current_user.id).order_by(ReserveParkingSpot.parking_time_stamp.desc()).all()

    # error messages passed via redirect and get. pulled from url
    error_msg   = request.args.get("general_error_message")
    success_msg = request.args.get("general_success_message")

    # Search inputs
    state       = request.args.get("state", "").strip()
    city        = request.args.get("city", "").strip()
    zip_code    = request.args.get("zip_code", "").strip()
    street_name = request.args.get("street_name", "").strip()

    # If any filter provided, validate & run the search
    if any([state, city, zip_code, street_name]):
        # State & City are required
        if not state or not city:
            return render_template(
                "dashboard_user.html",
                parking_lots=[],
                sorted_reservations=sorted_reservations,
                general_error_message="State and City are required.",
                general_success_message=success_msg
            )

        # Lets make the query
        query = ParkingLot.query.filter_by(is_active=True, state=state, city=city)
        if zip_code:
            query = query.filter_by(zip_code=zip_code)
        if street_name:
            query = query.filter(ParkingLot.street_name.ilike(f"{street_name}%"))

        parking_lots = query.all()

        # No results found for this location
        if not parking_lots:
            return render_template(
                "dashboard_user.html",
                parking_lots=[],
                sorted_reservations=sorted_reservations,
                general_error_message="Sorry! No parking lots found at your location.",
                general_success_message=success_msg
            )

        # If found: show matching lots
        return render_template(
            "dashboard_user.html",
            parking_lots=parking_lots,
            sorted_reservations=sorted_reservations,
            general_error_message=error_msg,
            general_success_message=success_msg
        )

    # Default first get (no search performed)
    return render_template(
        "dashboard_user.html",
        parking_lots=[],
        sorted_reservations=sorted_reservations,
        general_error_message=error_msg,
        general_success_message=success_msg
    )

@app.route("/user/search_available_parking_lots", methods=["POST"])
@login_required
def search_available_parking_lots():
    if current_user.is_admin:
        return "Unauthorized", 403

    state = request.form.get("state", "").strip()
    city = request.form.get("city", "").strip()
    zip_code = request.form.get("zip_code", "").strip()
    street_name = request.form.get("street_name", "").strip()

    return redirect(url_for(
        "dashboard_user",
        state=state,
        city=city,
        zip_code=zip_code,
        street_name=street_name
    ))

@app.route("/user/view_parking_lot_user/<int:parking_lot_id>", methods=["GET"])
@login_required
def view_parking_lot_user(parking_lot_id):
    if current_user.is_admin:
        return "Unauthorized", 403
    parking_lot = ParkingLot.query.get_or_404(parking_lot_id)
    if parking_lot.is_active == False:
        return "Can't view already deleted lot", 403

    return render_template("view_parking_lot_user.html", parking_lot=parking_lot)


@app.route("/user/reserve_parking_lot/<int:parking_lot_id>", methods=["POST"])
@login_required
def reserve_parking_lot(parking_lot_id):
    if current_user.is_admin:
        return "Unauthorized", 403

    vehicle_number = request.form.get("vehicle_number", "").strip()
    if not vehicle_number:
        return redirect(url_for("dashboard_user", general_error_message="Vehicle number is required."))

    parking_lot = ParkingLot.query.filter_by(id=parking_lot_id, is_active=True).first()
    if not parking_lot:
        return redirect(url_for("dashboard_user", general_error_message="Parking lot not found or inactive."))

    available_spot = ParkingSpot.query.filter_by(
        parking_lot_id=parking_lot_id, status="A", is_active=True
    ).order_by(ParkingSpot.id.asc()).first()

    if not available_spot:
        return redirect(url_for("dashboard_user", general_error_message="No available spots in this parking lot."))

    # create reservation then mark occupied
    reservation = ReserveParkingSpot()
    reservation.parking_spot_id=available_spot.id
    reservation.user_id=current_user.id
    reservation.parking_time_stamp=datetime.now()
    reservation.vehicle_number=vehicle_number
    db.session.add(reservation)
    db.session.flush()  # to get reservation id.

    available_spot.current_reservation_id = reservation.id
    available_spot.status = "O"


    db.session.commit()

    return redirect(url_for("dashboard_user", general_success_message=f"Booking successful! Spot #{available_spot.id} reserved."))

@app.route("/user/release_parking_spot/<int:parking_spot_id>", methods=["GET"])
@login_required
def release_parking_spot(parking_spot_id):
    if current_user.is_admin:
        return "Unauthorized", 403
    
    parking_spot = ParkingSpot.query.get_or_404(parking_spot_id)
    
    # Ensure the spot is currently occupied and assigned to the current user
    if parking_spot.status != "O" or not parking_spot.current_reservation_id:
        return redirect(url_for("dashboard_user", general_error_message="Spot is not currently occupied."))

    reservation = ReserveParkingSpot.query.get_or_404(parking_spot.current_reservation_id)

    if reservation.user_id != current_user.id or reservation.leaving_time_stamp:
            return redirect(url_for("dashboard_user", general_error_message="Invalid release request."))
    
    reservation.leaving_time_stamp = datetime.now()

    # Cost
    time_delta = reservation.leaving_time_stamp - reservation.parking_time_stamp
    total_hours = time_delta.total_seconds() / 3600  # fractional hours
    rate = parking_spot.parking_lot.price
    final_cost = round(total_hours * rate, 2)

    reservation.remarks = f"₹{final_cost:.2f} for {total_hours:.2f} hour(s)"
    reservation.final_cost = final_cost

    parking_spot.status = "A"
    parking_spot.current_reservation_id = None

    db.session.commit()

    return redirect(url_for("dashboard_user", general_success_message=f"Spot #{parking_spot.id} successfully released.  Total cost: ₹{final_cost:.2f}"))



######## CHARTS #########

## ADMIN CHARTS ##
@app.route("/admin/admin_charts", methods=["GET"])
@login_required
def admin_charts():
    if not current_user.is_admin:
        return "Unauthorized", 403

    return render_template("admin_charts.html")

@app.route("/admin/admin_charts_data")
@login_required
def admin_charts_data():
    if not current_user.is_admin:
        return "Unauthorized", 403

    #  Spot Status 
    total_spots = ParkingSpot.query.filter(ParkingSpot.is_active == True).count()
    occupied_spots = ParkingSpot.query.filter(
        ParkingSpot.is_active == True,
        ParkingSpot.status == "O"
    ).count()
    available_spots = total_spots - occupied_spots

    #  Reservation Duration Distribution 
    reservations = ReserveParkingSpot.query.filter(
        ReserveParkingSpot.leaving_time_stamp.isnot(None)
    ).all()

    duration_bins = [0, 1, 2, 4, 6, 12, 24, float("inf")]
    duration_labels = ["<1h", "1–2h", "2–4h", "4–6h", "6–12h", "12–24h", ">24h"]
    duration_counts = [0] * len(duration_labels)


    for r in reservations:
        duration = (r.leaving_time_stamp - r.parking_time_stamp).total_seconds() / 3600
        for i in range(len(duration_bins) - 1):
            if duration_bins[i] <= duration < duration_bins[i + 1]:
                duration_counts[i] += 1
                break


    return jsonify({
        "spotStatus": {
            "labels": ["Occupied", "Available"],
            "data": [occupied_spots, available_spots]
        },
        "reservationDurations": {
            "labels": duration_labels,
            "data": duration_counts
        }
    })

@app.route("/user/user_charts")
@login_required
def user_charts():
    if current_user.is_admin:
        return "Unauthorized", 403
    return render_template("user_charts.html")


@app.route("/user/user_charts_data")
@login_required
def user_charts_data():
    if current_user.is_admin:
        return "Unauthorized", 403

    # Pull all completed reservations for the logged-in user
    reservations = ReserveParkingSpot.query.filter(
        ReserveParkingSpot.user_id == current_user.id,
        ReserveParkingSpot.leaving_time_stamp.isnot(None)
    ).all()

    # Bin the reservation durations into ranges
    duration_bins = [0, 1, 2, 4, 6, 12, 24, float("inf")]
    duration_labels = ["<1hr", "1–2hr", "2–4hr", "4–6hr", "6–12hr", "12–24hr", ">24hr"]
    duration_counts = [0] * len(duration_labels)

    for r in reservations:
        duration = (r.leaving_time_stamp - r.parking_time_stamp).total_seconds() / 3600
        for i in range(len(duration_bins) - 1):
            if duration_bins[i] <= duration < duration_bins[i + 1]:
                duration_counts[i] += 1
                break

    # Count number of reservations per day of the week (Mon–Sun)
    weekday_counts = [0] * 7
    for r in reservations:
        weekday = r.parking_time_stamp.weekday()  # Monday = 0
        weekday_counts[weekday] += 1
    weekday_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    return jsonify({
        "reservationDurations": {
            "labels": duration_labels,
            "data": duration_counts
        },
        "reservationsByDay": {
            "labels": weekday_labels,
            "data": weekday_counts
        }
    })
