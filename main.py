# ======================================================================
# HOTEL MANAGEMENT SYSTEM API  (FastAPI + Pydantic + JSON storage)
# Run with:  uvicorn main:app --reload      then open  /docs
#
# File layout (the "5-section skeleton" from the blueprint):
#   Section 1 - Imports, constants and business-rule values
#   Section 2 - JSON storage (load_data / save_data)
#   Section 3 - Models (Pydantic)
#   Section 4 - Helper functions (find_..., check_role, dates)
#   Section 5 - Endpoints
# ======================================================================


# ----------------------------------------------------------------------
# SECTION 1 - IMPORTS & CONSTANTS
# ----------------------------------------------------------------------
import json
import os
from datetime import date

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
# BaseModel: the parent model for all the models which we create
# Field: lets us attach rules

app = FastAPI(title="Hotel Management API")

# Business rules (change these numbers to change the rule - useful for the live demo)
MAX_ACTIVE_BOOKINGS = 2      # a guest can hold at most this many active bookings
LATE_FEE_PER_DAY = 1000      # rupees charged per day of late check-out

# Role names (the value that comes in the X-Role header)
ROLE_GUEST = "guest"
ROLE_MANAGER = "manager"

# Booking statuses that mean "this booking is still alive"
ACTIVE_STATUSES = ["booked", "checked_in"]

# Allowed values (we check these with a simple "if ... not in" instead of Literal)
ROOM_TYPES = ["single", "double", "suite"]
BOOKING_STATUSES = ["booked", "checked_in", "checked_out", "cancelled"]
ACTIONS = ["check_in", "check_out", "cancel"]

# File locations (this does not create the files, it only builds the absolute path)
BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
ROOMS_FILE = os.path.join(BASE_FOLDER, "rooms.json")
GUESTS_FILE = os.path.join(BASE_FOLDER, "guests.json")
BOOKINGS_FILE = os.path.join(BASE_FOLDER, "bookings.json")

# Starter data - used when a JSON file is missing or corrupt
initial_rooms = [
    {"id": 1, "room_number": 101, "room_type": "single", "price_per_night": 1500,
     "capacity": 1, "is_maintenance": False},
    {"id": 2, "room_number": 102, "room_type": "double", "price_per_night": 2500,
     "capacity": 2, "is_maintenance": False},
    {"id": 3, "room_number": 201, "room_type": "suite", "price_per_night": 5000,
     "capacity": 4, "is_maintenance": False},
    {"id": 4, "room_number": 202, "room_type": "double", "price_per_night": 2800,
     "capacity": 3, "is_maintenance": True},
]

initial_guests = [
    {"id": 1, "name": "Ravi Kumar", "email": "ravi@example.com",
     "phone": "9876543210", "id_proof_number": "AADHAAR-1111"},
    {"id": 2, "name": "Priya Sharma", "email": "priya@example.com",
     "phone": "9123456780", "id_proof_number": "AADHAAR-2222"},
]

initial_bookings = []


# ----------------------------------------------------------------------
# SECTION 2 - JSON STORAGE
# ----------------------------------------------------------------------
def save_data(file_path, data):
    # "w" = write mode, utf-8 handles all characters, indent=2 makes the file readable
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def make_starter_data(file_path, starter_list):
    # Write the starter data into the file and return it
    data = []
    for item in starter_list:
        data.append(dict(item))
    save_data(file_path, data)
    return data


def load_data(file_path, starter_list):
    # Case 1: file does not exist (same idea as load_books in class)
    if not os.path.exists(file_path):
        return make_starter_data(file_path, starter_list)

    # Case 2: file exists but the JSON inside is broken (missing brackets, empty file, ...)
    # json.load() raises json.JSONDecodeError. "try" runs the risky code,
    # and "except" runs only if that error happens, so the server does not crash.
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError:
        print("WARNING: " + file_path + " is corrupt. Resetting it to the starter data.")
        return make_starter_data(file_path, starter_list)


rooms = load_data(ROOMS_FILE, initial_rooms)
guests = load_data(GUESTS_FILE, initial_guests)
bookings = load_data(BOOKINGS_FILE, initial_bookings)


# ----------------------------------------------------------------------
# SECTION 3 - MODELS (the shape of data the API takes in / gives out)
# ----------------------------------------------------------------------

# ----- Room -----
class RoomIn(BaseModel):
    room_number: int = Field(ge=100, le=999)
    room_type: str = Field(pattern=r"^(single|double|suite)$")
    price_per_night: int = Field(gt=0)
    capacity: int = Field(ge=1, le=6)
    is_maintenance: bool = False


class RoomOut(BaseModel):
    id: int
    room_number: int
    room_type: str
    price_per_night: int
    capacity: int
    is_maintenance: bool
    status: str                     # computed: available / occupied / maintenance


class RoomUpdate(BaseModel):        # used by PATCH - every field is optional
    price_per_night: int | None = Field(default=None, gt=0)
    is_maintenance: bool | None = None


# ----- Guest -----
class GuestIn(BaseModel):           # used by POST and PUT
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = Field(pattern=r"^\d{10}$")
    id_proof_number: str = Field(min_length=1, max_length=30)


class GuestOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    id_proof_number: str


# ----- Booking -----
class BookingIn(BaseModel):
    room_id: int = Field(gt=0)
    guest_id: int = Field(gt=0)
    check_in_date: date         # YYYY-MM-DD  (FastAPI checks it and gives 422 if it is wrong)
    check_out_date: date        # YYYY-MM-DD


class BookingOut(BaseModel):
    id: int
    room_id: int
    guest_id: int
    check_in_date: str
    check_out_date: str
    nights: int
    total_amount: int
    status: str
    late_fee: int


# ----------------------------------------------------------------------
# SECTION 4 - HELPER FUNCTIONS (no endpoint of their own)
# ----------------------------------------------------------------------
def check_role(x_role, allowed_roles):
    # No header, or a header we don't know (like "admin")  -> 401
    if x_role is None or x_role not in [ROLE_GUEST, ROLE_MANAGER]:
        raise HTTPException(status_code=401, detail="Missing or invalid X-Role header")
    # Known role, but not allowed on this endpoint -> 403
    if x_role not in allowed_roles:
        raise HTTPException(status_code=403, detail="This role is not allowed to do this")


def find_room_position(room_id):
    for i in range(len(rooms)):
        if rooms[i]["id"] == room_id:
            return i
    raise HTTPException(status_code=404, detail="Room not found")


def find_guest_position(guest_id):
    for i in range(len(guests)):
        if guests[i]["id"] == guest_id:
            return i
    raise HTTPException(status_code=404, detail="Guest not found")


def find_booking_position(booking_id):
    for i in range(len(bookings)):
        if bookings[i]["id"] == booking_id:
            return i
    raise HTTPException(status_code=404, detail="Booking not found")


def parse_date(text):
    # Stored dates are always saved as "YYYY-MM-DD", so  "2026-11-20"  ->  date object
    return date.fromisoformat(text)


def get_today(today):
    # ?today=YYYY-MM-DD lets us test late fees / past dates. If not given, use the real today.
    # (today is already a date object here, FastAPI converted and checked it for us)
    if today is None:
        return date.today()
    return today


def room_has_active_booking(room_id):
    for b in bookings:
        if b["room_id"] == room_id and b["status"] in ACTIVE_STATUSES:
            return True
    return False


def guest_has_active_booking(guest_id):
    for b in bookings:
        if b["guest_id"] == guest_id and b["status"] in ACTIVE_STATUSES:
            return True
    return False


def get_room_status(room):
    if room["is_maintenance"]:
        return "maintenance"
    for b in bookings:
        if b["room_id"] == room["id"] and b["status"] == "checked_in":
            return "occupied"
    return "available"


def room_view(room):
    # stored room + the computed "status" field
    result = dict(room)
    result["status"] = get_room_status(room)
    return result


# ----------------------------------------------------------------------
# SECTION 5 - ENDPOINTS
# ----------------------------------------------------------------------

# ======================= HEALTH =======================
@app.get("/health", summary="Check server status")
def health():
    return {"status": "ok"}


# ======================= ROOMS =======================
@app.get("/rooms", response_model=list[RoomOut], summary="List rooms (public)")
def list_rooms(room_type: str | None = None, only_available: bool = False):
    if room_type is not None and room_type not in ROOM_TYPES:
        raise HTTPException(status_code=422, detail="room_type must be single, double or suite")
    result = []
    for room in rooms:
        if room_type is not None and room["room_type"] != room_type:
            continue
        view = room_view(room)
        if only_available and view["status"] != "available":
            continue
        result.append(view)
    return result


@app.get("/rooms/{room_id}", response_model=RoomOut, summary="Get a room by ID (public)")
def get_room(room_id: int):
    position = find_room_position(room_id)
    return room_view(rooms[position])


@app.post("/rooms", response_model=RoomOut, status_code=201, summary="Add a room (manager)")
def add_room(body: RoomIn, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])

    for room in rooms:
        if room["room_number"] == body.room_number:
            raise HTTPException(status_code=409, detail="Room number already exists")

    new_id = max([room["id"] for room in rooms], default=0) + 1
    new_room = {"id": new_id, "room_number": body.room_number, "room_type": body.room_type,
                "price_per_night": body.price_per_night, "capacity": body.capacity,
                "is_maintenance": body.is_maintenance}
    rooms.append(new_room)
    save_data(ROOMS_FILE, rooms)
    return room_view(new_room)


@app.patch("/rooms/{room_id}", response_model=RoomOut,
           summary="Update room price / maintenance (manager)")
def update_room(room_id: int, body: RoomUpdate, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    position = find_room_position(room_id)

    changes = body.model_dump(exclude_none=True)    # only the fields that were sent
    # A room with active bookings cannot be sent to maintenance
    if changes.get("is_maintenance") is True and room_has_active_booking(room_id):
        raise HTTPException(status_code=409,
                            detail="Room has active bookings, cannot put it in maintenance")

    for key, value in changes.items():
        rooms[position][key] = value
    save_data(ROOMS_FILE, rooms)
    return room_view(rooms[position])


@app.delete("/rooms/{room_id}", status_code=204, summary="Delete a room (manager)")
def delete_room(room_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    position = find_room_position(room_id)

    if room_has_active_booking(room_id):
        raise HTTPException(status_code=409, detail="Room has active bookings, cannot delete")

    rooms.pop(position)
    save_data(ROOMS_FILE, rooms)


# ======================= GUESTS =======================
@app.post("/guests", response_model=GuestOut, status_code=201,
          summary="Register a guest (manager)")
def add_guest(body: GuestIn, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])

    for guest in guests:
        if guest["email"].lower() == body.email.lower():
            raise HTTPException(status_code=409, detail="Email already registered")

    new_id = max([guest["id"] for guest in guests], default=0) + 1
    new_guest = {"id": new_id, "name": body.name, "email": body.email,
                 "phone": body.phone, "id_proof_number": body.id_proof_number}
    guests.append(new_guest)
    save_data(GUESTS_FILE, guests)
    return new_guest


@app.get("/guests", response_model=list[GuestOut], summary="List all guests (manager)")
def list_guests(x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    return guests


@app.get("/guests/{guest_id}", response_model=GuestOut, summary="Get a guest by ID")
def get_guest(guest_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_GUEST, ROLE_MANAGER])
    position = find_guest_position(guest_id)
    return guests[position]


@app.put("/guests/{guest_id}", response_model=GuestOut,
         summary="Replace a guest's details (manager)")
def replace_guest(guest_id: int, body: GuestIn, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    position = find_guest_position(guest_id)

    # email must stay unique (ignore the guest we are editing)
    for guest in guests:
        if guest["id"] != guest_id and guest["email"].lower() == body.email.lower():
            raise HTTPException(status_code=409, detail="Email already registered")

    guests[position] = {"id": guest_id, "name": body.name, "email": body.email,
                        "phone": body.phone, "id_proof_number": body.id_proof_number}
    save_data(GUESTS_FILE, guests)
    return guests[position]


@app.delete("/guests/{guest_id}", status_code=204, summary="Delete a guest (manager)")
def delete_guest(guest_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    position = find_guest_position(guest_id)

    if guest_has_active_booking(guest_id):
        raise HTTPException(status_code=409, detail="Guest has active bookings, cannot delete")

    guests.pop(position)
    save_data(GUESTS_FILE, guests)


# ======================= BOOKINGS =======================
@app.post("/bookings", response_model=BookingOut, status_code=201,
          summary="Reserve a room (guest / manager)")
def create_booking(body: BookingIn, today: date | None = None,
                   x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_GUEST, ROLE_MANAGER])

    room = rooms[find_room_position(body.room_id)]      # 404 if room does not exist
    find_guest_position(body.guest_id)                  # 404 if guest does not exist

    today_date = get_today(today)
    check_in = body.check_in_date                       # already date objects
    check_out = body.check_out_date

    # Rule 6: invalid dates -> 400
    if check_in < today_date:
        raise HTTPException(status_code=400, detail="Check-in date is in the past")
    if check_out <= check_in:
        raise HTTPException(status_code=400, detail="Check-out must be after check-in")

    # Rule 1a: maintenance block -> 409
    if room["is_maintenance"]:
        raise HTTPException(status_code=409, detail="Room is under maintenance")

    # Rule 1b: no double-booking (overlap check) -> 409
    for b in bookings:
        if b["room_id"] == body.room_id and b["status"] in ACTIVE_STATUSES:
            old_in = parse_date(b["check_in_date"])
            old_out = parse_date(b["check_out_date"])
            if check_in < old_out and check_out > old_in:
                raise HTTPException(status_code=409,
                                    detail="Room is already booked for these dates")

    # Rule 2: maximum active bookings per guest -> 409
    active_count = 0
    for b in bookings:
        if b["guest_id"] == body.guest_id and b["status"] in ACTIVE_STATUSES:
            active_count += 1
    if active_count >= MAX_ACTIVE_BOOKINGS:
        raise HTTPException(status_code=409,
                            detail="Guest already has the maximum number of active bookings")

    nights = (check_out - check_in).days
    new_id = max([b["id"] for b in bookings], default=0) + 1
    new_booking = {"id": new_id, "room_id": body.room_id, "guest_id": body.guest_id,
                   "check_in_date": str(check_in), "check_out_date": str(check_out),
                   "nights": nights, "total_amount": nights * room["price_per_night"],
                   "status": "booked", "late_fee": 0}
    bookings.append(new_booking)
    save_data(BOOKINGS_FILE, bookings)
    return new_booking


@app.get("/bookings", response_model=list[BookingOut], summary="List all bookings (manager)")
def list_bookings(status: str | None = None, x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])
    if status is not None and status not in BOOKING_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid status filter")
    result = []
    for b in bookings:
        if status is not None and b["status"] != status:
            continue
        result.append(b)
    return result


@app.post("/bookings/{booking_id}/status", response_model=BookingOut,
          summary="Check in / check out / cancel a booking")
def change_booking_status(booking_id: int,
                          action: str,
                          today: date | None = None,
                          x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_GUEST, ROLE_MANAGER])
    if action not in ACTIONS:
        raise HTTPException(status_code=422, detail="action must be check_in, check_out or cancel")
    # guests may only cancel; check-in / check-out is for managers
    if action != "cancel":
        check_role(x_role, [ROLE_MANAGER])

    position = find_booking_position(booking_id)
    booking = bookings[position]
    today_date = get_today(today)

    # Rule 3: strict status lifecycle  booked -> checked_in -> checked_out
    if action == "check_in":
        if booking["status"] != "booked":
            raise HTTPException(status_code=409, detail="Only a 'booked' booking can be checked in")
        booking["status"] = "checked_in"

    elif action == "check_out":
        if booking["status"] != "checked_in":
            raise HTTPException(status_code=409,
                                detail="Only a 'checked_in' booking can be checked out")
        # Rule 6: cannot check out before the check-in date
        if today_date < parse_date(booking["check_in_date"]):
            raise HTTPException(status_code=400, detail="Cannot check out before check-in date")
        # Rule 4: late check-out penalty
        due_date = parse_date(booking["check_out_date"])
        late_days = 0
        if today_date > due_date:
            late_days = (today_date - due_date).days
        booking["late_fee"] = late_days * LATE_FEE_PER_DAY
        booking["status"] = "checked_out"

    else:  # cancel
        if booking["status"] != "booked":
            raise HTTPException(status_code=409, detail="Only a 'booked' booking can be cancelled")
        booking["status"] = "cancelled"

    save_data(BOOKINGS_FILE, bookings)
    return booking


# ======================= STATS =======================
@app.get("/stats", summary="Hotel summary report (manager)")
def get_stats(x_role: str | None = Header(default=None)):
    check_role(x_role, [ROLE_MANAGER])

    # occupancy = rooms with a checked-in guest / total rooms
    occupied_rooms = 0
    for room in rooms:
        if get_room_status(room) == "occupied":
            occupied_rooms += 1
    occupancy_rate = 0.0
    if len(rooms) > 0:
        occupancy_rate = round(occupied_rooms * 100 / len(rooms), 2)

    # revenue only counts stays that are finished (checked_out)
    stay_revenue = 0
    total_late_fees = 0
    for b in bookings:
        if b["status"] == "checked_out":
            stay_revenue += b["total_amount"]
            total_late_fees += b["late_fee"]

    # top room = room with the most non-cancelled bookings
    counts = {}
    for b in bookings:
        if b["status"] != "cancelled":
            counts[b["room_id"]] = counts.get(b["room_id"], 0) + 1
    top_room_id = None
    top_count = 0
    for room_id, count in counts.items():
        if count > top_count:
            top_room_id = room_id
            top_count = count

    return {"total_rooms": len(rooms),
            "occupied_rooms": occupied_rooms,
            "occupancy_rate_percent": occupancy_rate,
            "stay_revenue": stay_revenue,
            "total_late_fees": total_late_fees,
            "total_revenue": stay_revenue + total_late_fees,
            "top_room_id": top_room_id,
            "top_room_bookings": top_count}
