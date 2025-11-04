# Vehicle Parking Reservation System

This project is a lightweight, high-performance web application built with Flask-SQLAlchemy for managing vehicle parking. It allows administrators to manage parking lots and spots, while users can find and reserve parking.

## Table of Contents

- [Vehicle Parking Reservation System](#vehicle-parking-reservation-system)
  - [Table of Contents](#table-of-contents)
  - [Features](#features)
  - [System Overview](#system-overview)
  - [Architecture](#architecture)
  - [Data Model](#data-model)
  - [ER Diagram Summary](#er-diagram-summary)
  - [Implemented Features (Routes)](#implemented-features-routes)
    - [Authentication](#authentication)
    - [Admin](#admin)
    - [User](#user)
  - [Performance \& Indexing](#performance--indexing)
  - [Business Rules \& Integrity](#business-rules--integrity)
  - [Security](#security)
  - [Deployment \& Initialization](#deployment--initialization)
  - [Technologies \& Tools Used](#technologies--tools-used)
  - [Project Video](#project-video)
  - [How to Run Project](#how-to-run-project)

## Features

* **Admin Management**: Create, edit, and manage parking lots and spots.
* **User Management**: User login/signup.
* **Parking Spot Reservation**: Users can browse and reserve parking spots (in the complete flow).
* **Location-based Search**: Browse parking lots via location filters.
* **Auditability**: Soft deletion for auditability.
* **SQL-first Querying**: Design favors SQL-first querying.
* **Server-rendered Pages**: Uses server-rendered pages.

## System Overview

The application is a Flask application utilizing Jinja2 for templating. Flask-Login handles user authentication and session management. The data layer is built with SQLAlchemy models, defining `Users`, `ParkingLots`, `ParkingSpots`, and `ReserveParkingSpots`.

The system incorporates indexes to facilitate fast lookups for login, admin/user filtering, and location-based parking lot searches. Administrative workflows encompass creating and editing parking lots, generating spots in bulk, implementing soft deletions, managing user lists and details, and providing a reservation summary view.

## Architecture

* **Application Layer**: Features are grouped into function-based routes for authentication, administration, and user functionalities.
* **Data Layer**: Utilizes SQLAlchemy ORM with explicitly defined relationships and composite indexes.
* **Security Layer**: Implements hashed passwords using Werkzeug, role-based access control via `is_admin`, and required login for protected views.

## Data Model

The application's data model, defined through SQLAlchemy, includes the following entities:

* **User** (table: `user`)
  * `id` (Primary Key)
  * `username` (unique, indexed)
  * `password_hash`
  * `fullname`
  * `zip_code`
  * `dob`
  * `is_admin` (indexed)
  * **Relation**: `reservations` (one-to-many)

* **ParkingLot** (table: `parkinglots`)
  * `id` (Primary Key)
  * `prime_location_name`
  * `street_name`
  * `state`
  * `city`
  * `zip_code`
  * `price`
  * `maximum_number_of_spots`
  * `is_active` (indexed)
  * **Relations**: `parking_spots` (all), `active_spots` (view-only, where `is_active=True`)
  * **Indexes**: `idx_is_active_state_city_zip_street`; `idx_is_active_state_city_street`

* **ParkingSpot** (table: `parkingspots`)
  * `id` (Primary Key)
  * `parking_lot_id` (Foreign Key, indexed)
  * `status` ('A' for Available, 'O' for Occupied, indexed)
  * `is_active` (indexed)
  * `current_reservation_id` (Foreign Key, indexed)
  * **Relations**: `parking_lot`, `reservations`, `current_reservation` (zero or one)
  * **Index**: `idx_is_active_parking_lot_id_status`

* **ReserveParkingSpot** (table: `reserveparkingspots`)
  * `id` (Primary Key)
  * `parking_spot_id` (Foreign Key)
  * `user_id` (Foreign Key, indexed)
  * `parking_time_stamp`
  * `leaving_time_stamp` (nullable)
  * `vehicle_number`
  * `final_cost`
  * **Relations**: `parking_spot`, `user`

## ER Diagram Summary

The relationships between the data models are summarized as follows:

* `User` 1-* `ReserveParkingSpot`
* `ParkingLot` 1-* `ParkingSpot`
* `ParkingSpot` 1-* `ReserveParkingSpot`
* `ParkingSpot` 1-0..1 `ReserveParkingSpot` (via `current_reservation`)

Soft deletion is implemented for lots and spots to preserve history.

![ER Diagram](https://github.com/24f1002410/parking-app/blob/main/er_diagram.png?raw=true)

## Implemented Features (Routes)

### Authentication

* `/`, `/login`, `/signup`, `/logout`
* Login validates email format and uses indexed username lookup.
* Signup checks for duplicate usernames and hashes passwords.

### Admin

* `/dashboard_admin`: Supports index-friendly filters by state, city, ZIP, and street prefix.
* `/admin/parking_lot/add`: Creates a new parking lot and generates available ('A' status) spots.
* `/admin/parking_lot/edit/<id>`: Allows resizing of a parking lot with invariants; excess available spots are soft-deleted.
* `/admin/parking_lot/delete/<id>`: Soft-deletes a parking lot only if there are no occupied spots.
* View lot/spot pages.
* Delete spot (only when `status='A'`).
* User list and detail views.
* Refined ID search.
* Reservation summary view.

### User

* `/user/dashboard`: Provides location search functionality (State & City required; optional ZIP and street prefix).
* A POST helper redirects to the dashboard with query parameters.

## Performance & Indexing

Key fields are indexed to optimize query performance:

* `user.username`, `user.is_admin`
* `parkinglots` composite indexes for `is_active` + location columns
* `parkingspots` composite index (`is_active`, `parking_lot_id`, `status`)
* `reserveparkingspots.user_id`

Search queries are designed to align with these indexes for efficiency. The `active_spots` relationship is defined as view-only to prevent unintended write operations.

## Business Rules & Integrity

* **Soft Deletion**: Parking lots and spots use `is_active` for soft deletion, preserving historical data.
* **Admin Operations**: Admin pages prevent operations on entities marked as deleted.
* **Spot Status**: Parking spots have a `status` of 'A' (Available) or 'O' (Occupied).
* **Spot Deletion**: Deleting a spot is permitted only when its `status` is 'A'.
* **Lot Resizing**: Lot resizing cannot reduce the number of spots below the count of currently occupied spots.
* **Shrinking Lots**: When shrinking a lot, available spots are hidden rather than permanently deleted.

## Security

* **Password Hashing**: Passwords are hashed using Werkzeug.
* **Authentication**: Access to protected routes requires user login.
* **Role-Based Access**: Admin-only sections are gated by checking the `is_admin` status.
* **Email Validation**: Email format is validated during both login and signup processes.

## Deployment & Initialization

* Database tables are created automatically upon application startup.
* If no admin user exists, a default admin account is seeded into the database.
* The project uses Flask with Jinja2 templates for the web framework, SQLAlchemy for Object Relational Mapping (ORM), and Flask-Login for session management.

## Technologies & Tools Used

* Python 3
* Flask
* Flask-Login
* SQLAlchemy
* Werkzeug Security
* Jinja2 templates
* Regular expressions (for email validation)
* Datetime utilities
* Frontend templates typically use Bootstrap for layout and styling (outside this code excerpt).

## Project Video

You can view the project demonstration video here:  
[Project Video](https://drive.google.com/file/d/14MiCxr6usB9Fv_NvcPMGMM_x85-u22VW/view?usp=sharing)

## How to Run Project

1. **Create and activate virtual environment**

   On **macOS/Linux**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

   On **Windows**:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Flask application**
   ```bash
   flask --app app.py --debug run
   ```

> **NOTE**: I have used AI to create certain parts of the front end since front end is not the main focus of MAD1. For backend, there has been almost no use of AI and it is completely written and structured on my own.
