from datetime import date, datetime
from email.policy import default

from sqlalchemy import and_
from sqlalchemy.orm import foreign

from flask_login import UserMixin

from application.extensions import db, login_manager
from werkzeug.security import generate_password_hash, check_password_hash


class User(db.Model, UserMixin):
    __tablename__ = "user"
    id = db.Column(
        db.Integer,
        autoincrement=True,
        primary_key=True,
    )
    username = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    fullname = db.Column(db.String(255), nullable=False)
    zip_code = db.Column(db.String(16), nullable=False)
    dob = db.Column(db.Date(), nullable=False)
    is_admin = db.Column(db.Boolean(), nullable=False, default=False, index=True)

    # ORM Relations
    reservations = db.relationship(
        "ReserveParkingSpot", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class ParkingLot(db.Model):
    __tablename__ = "parkinglots"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    prime_location_name = db.Column(db.String(255), nullable=False)
    street_name = db.Column(db.String(511), nullable=False)
    state = db.Column(db.String(64), nullable=False)
    city = db.Column(db.String(128), nullable=False)
    zip_code = db.Column(db.String(16), nullable=False)
    price = db.Column(db.Float, nullable=False)
    maximum_number_of_spots = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    # full set of spots (all, active or not)
    parking_spots = db.relationship(
        "ParkingSpot",
        back_populates="parking_lot",
        order_by="ParkingSpot.id"
    )

    # filtered read-only relationship (only active)
    active_spots = db.relationship(
        "ParkingSpot",
        primaryjoin=lambda: and_(
            foreign(ParkingSpot.parking_lot_id) == ParkingLot.id,
            ParkingSpot.is_active == True
    ),
    viewonly=True
)

    __table_args__ = (
        db.Index("idx_is_active_state_city_zip_street", "is_active", "state", "city", "zip_code", "street_name"),
        db.Index("idx_is_active_state_city_street", "is_active", "state", "city", "street_name"),
    )


class ParkingSpot(db.Model):
    __tablename__ = "parkingspots"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    parking_lot_id = db.Column(
        db.Integer, db.ForeignKey("parkinglots.id"), nullable=False, index=True
    )

    status = db.Column(
        db.String, nullable=False, default="A", index=True  # A = Available, O = Occupied
    )

    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    current_reservation_id = db.Column(
        db.Integer,
        db.ForeignKey("reserveparkingspots.id"),
        nullable=True,
        index=True
    )

    # Relationships
    parking_lot = db.relationship("ParkingLot", back_populates="parking_spots")

    reservations = db.relationship(
        "ReserveParkingSpot",
        back_populates="parking_spot",
        foreign_keys="[ReserveParkingSpot.parking_spot_id]"
    )

    current_reservation = db.relationship(
        "ReserveParkingSpot",
        foreign_keys=[current_reservation_id],
        uselist=False
    )

    __table_args__ = (
        db.Index("idx_is_active_parking_lot_id_status", "is_active", "parking_lot_id", "status"),
    )


class ReserveParkingSpot(db.Model):
    __tablename__ = "reserveparkingspots"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    parking_spot_id = db.Column(
        db.Integer, db.ForeignKey("parkingspots.id"), nullable=False
    )

    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False, index=True
    )

    parking_time_stamp = db.Column(db.DateTime, nullable=False)
    leaving_time_stamp = db.Column(db.DateTime, nullable=True)  # Can be null
    vehicle_number = db.Column(db.String(511), nullable=False)

    final_cost = db.Column(db.Float(precision=2), nullable=True)

    # Relationships
    parking_spot = db.relationship(
        "ParkingSpot",
        back_populates="reservations",
        foreign_keys=[parking_spot_id]
    )

    user = db.relationship("User", back_populates="reservations")



# Create all tables
db.create_all()

# Check if an admin user already exists
admin = User.query.filter_by(is_admin=True).first()
if not admin:
    admin = User()
    admin.username = "admin@parking.local"
    admin.fullname = "Administrator"
    admin.zip_code = "000000"
    admin.dob = date(1990, 1, 1)
    admin.is_admin = True

    admin.set_password(
        "adminpassword@@##"
    )  # Replace with a secure password in production
    db.session.add(admin)
    db.session.commit()


