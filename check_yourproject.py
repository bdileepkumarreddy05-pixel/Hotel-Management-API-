"""check_yourproject.py - runs the test checklist against a RUNNING Hotel API

It sends requests to the Hotel Management API and checks the status code
and, where needed, the reply returned by the server.

HOW TO USE IT
    1. Stop the server, delete rooms.json, guests.json and bookings.json,
       then start the server again:
            uvicorn main:app --reload
    2. Install requests once:
            pip install requests
    3. Run:
            python check_yourproject.py
       To test a server on another port:
            python check_yourproject.py http://127.0.0.1:8010
    4. Every line says PASS or FAIL.

The restart test is done by hand at the end: stop the server, start it again,
and check GET /rooms, GET /guests and GET /bookings.
"""

import sys
import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
MANAGER = {"X-Role": "manager"}
GUEST = {"X-Role": "guest"}

passed = 0
failed = 0


def check(name, response, expected_status, test=None):
    """Check the status code and, if supplied, the response body."""
    global passed, failed

    ok = response.status_code == expected_status
    if ok and test is not None:
        try:
            ok = test(response.json())
        except (ValueError, TypeError, KeyError, IndexError):
            ok = False

    if ok:
        passed = passed + 1
        print("PASS  " + name)
    else:
        failed = failed + 1
        print("FAIL  " + name + "   (got " + str(response.status_code)
              + ", expected " + str(expected_status) + ")   " + response.text[:150])
    return response


def get(path, headers=None):
    return requests.get(BASE + path, headers=headers, timeout=5)


def post(path, body=None, headers=None):
    return requests.post(BASE + path, json=body, headers=headers, timeout=5)


def patch(path, body, headers=None):
    return requests.patch(BASE + path, json=body, headers=headers, timeout=5)


def put(path, body, headers=None):
    return requests.put(BASE + path, json=body, headers=headers, timeout=5)


def delete(path, headers=None):
    return requests.delete(BASE + path, headers=headers, timeout=5)


# ---------------------------------------------------------------- clean start?
try:
    start_rooms = get("/rooms").json()
    start_guests = get("/guests", MANAGER).json()
    start_bookings = get("/bookings", MANAGER).json()
except requests.exceptions.ConnectionError:
    print("Cannot reach the server at " + BASE + ". Is it running?")
    sys.exit(1)

if (len(start_rooms) != 4 or len(start_guests) != 2
        or len(start_bookings) != 0):
    print("The data is not a clean start. Stop the server, delete rooms.json,")
    print("guests.json and bookings.json, start the server again, then re-run.")
    sys.exit(1)

print("\nClean start confirmed: 4 rooms, 2 guests and no bookings.")


print("\n--- 1. Health and room browsing (no role needed) ---")
check("GET /health", get("/health"), 200, lambda d: d["status"] == "ok")
check("GET /rooms lists the 4 starter rooms", get("/rooms"), 200,
      lambda d: len(d) == 4)
check("GET /rooms/1 returns room 101", get("/rooms/1"), 200,
      lambda d: d["room_number"] == 101)
check("GET /rooms/99 returns 404", get("/rooms/99"), 404)
check("GET /rooms?room_type=double filters the 2 double rooms",
      get("/rooms?room_type=double"), 200, lambda d: len(d) == 2)
check("GET /rooms?only_available=true hides the maintenance room",
      get("/rooms?only_available=true"), 200, lambda d: len(d) == 3)
check("unknown room_type filter returns 422",
      get("/rooms?room_type=penthouse"), 422)


print("\n--- 2. Adding, changing and deleting rooms ---")
new_room = {"room_number": 301, "room_type": "single", "price_per_night": 1800,
            "capacity": 1, "is_maintenance": False}
check("POST /rooms without a role -> 401", post("/rooms", new_room), 401)
check("POST /rooms with an unknown role -> 401",
      post("/rooms", new_room, {"X-Role": "admin"}), 401)
check("POST /rooms as guest -> 403", post("/rooms", new_room, GUEST), 403)
check("invalid room type -> 422",
      post("/rooms", {**new_room, "room_type": "penthouse"}, MANAGER), 422)
check("zero room price -> 422",
      post("/rooms", {**new_room, "price_per_night": 0}, MANAGER), 422)
check("room capacity zero -> 422",
      post("/rooms", {**new_room, "capacity": 0}, MANAGER), 422)
created_room = check("POST /rooms as manager -> 201",
                     post("/rooms", new_room, MANAGER), 201,
                     lambda d: d["id"] == 5 and d["status"] == "available")
if created_room.status_code != 201:
    print("Room creation did not return the expected result. Stopping the checks.")
    sys.exit(1)
room_id = created_room.json()["id"]
check("duplicate room number -> 409", post("/rooms", new_room, MANAGER), 409)
check("GET the newly added room", get("/rooms/" + str(room_id)), 200,
      lambda d: d["room_number"] == 301)
check("PATCH room without a role -> 401",
      patch("/rooms/" + str(room_id), {"price_per_night": 1900}), 401)
check("PATCH room as guest -> 403",
      patch("/rooms/" + str(room_id), {"price_per_night": 1900}, GUEST), 403)
check("PATCH room price as manager -> 200",
      patch("/rooms/" + str(room_id), {"price_per_night": 1900}, MANAGER), 200,
      lambda d: d["price_per_night"] == 1900)
check("PATCH room with zero price -> 422",
      patch("/rooms/" + str(room_id), {"price_per_night": 0}, MANAGER), 422)
check("PATCH a missing room -> 404", patch("/rooms/99", {"price_per_night": 1900}, MANAGER), 404)
check("DELETE room without a role -> 401", delete("/rooms/" + str(room_id)), 401)
check("DELETE a missing room -> 404", delete("/rooms/99", MANAGER), 404)


print("\n--- 3. Guest registration and details ---")
new_guest = {"name": "Meera Nair", "email": "meera@example.com",
             "phone": "9000000003", "id_proof_number": "TEST-ID-003"}
check("POST /guests without a role -> 401", post("/guests", new_guest), 401)
check("POST /guests as guest -> 403", post("/guests", new_guest, GUEST), 403)
check("invalid guest email -> 422",
      post("/guests", {**new_guest, "email": "not-an-email"}, MANAGER), 422)
check("invalid guest phone -> 422",
      post("/guests", {**new_guest, "phone": "123"}, MANAGER), 422)
created_guest = check("POST /guests as manager -> 201",
                      post("/guests", new_guest, MANAGER), 201,
                      lambda d: d["id"] == 3)
if created_guest.status_code != 201:
    print("Guest registration did not return the expected result. Stopping the checks.")
    sys.exit(1)
guest_id = created_guest.json()["id"]
check("duplicate email in a different case -> 409",
      post("/guests", {**new_guest, "email": "MEERA@EXAMPLE.COM"}, MANAGER), 409)
check("GET /guests without a role -> 401", get("/guests"), 401)
check("GET /guests as guest -> 403", get("/guests", GUEST), 403)
check("GET /guests as manager", get("/guests", MANAGER), 200,
      lambda d: len(d) == 3)
check("GET /guests/1 as guest", get("/guests/1", GUEST), 200,
      lambda d: d["id"] == 1)
check("GET /guests/1 without a role -> 401", get("/guests/1"), 401)
check("GET /guests/99 -> 404", get("/guests/99", GUEST), 404)
updated_guest = {**new_guest, "name": "Meera N. Nair"}
check("PUT guest details as manager -> 200",
      put("/guests/" + str(guest_id), updated_guest, MANAGER), 200,
      lambda d: d["name"] == "Meera N. Nair")
check("PUT guest details without a role -> 401",
      put("/guests/" + str(guest_id), updated_guest), 401)
check("PUT guest details as guest -> 403",
      put("/guests/" + str(guest_id), updated_guest, GUEST), 403)
check("PUT with another guest's email -> 409",
      put("/guests/" + str(guest_id),
          {**updated_guest, "email": "ravi@example.com"}, MANAGER), 409)
check("PUT a missing guest -> 404", put("/guests/99", updated_guest, MANAGER), 404)
check("DELETE guest without a role -> 401", delete("/guests/" + str(guest_id)), 401)
check("DELETE a missing guest -> 404", delete("/guests/99", MANAGER), 404)


print("\n--- 4. Creating bookings and checking the rules ---")
booking = {"room_id": 1, "guest_id": 1,
           "check_in_date": "2030-01-10", "check_out_date": "2030-01-12"}
check("POST /bookings without a role -> 401",
      post("/bookings?today=2030-01-01", booking), 401)
check("booking with a missing room -> 404",
      post("/bookings?today=2030-01-01", {**booking, "room_id": 99}, GUEST), 404)
check("booking with a missing guest -> 404",
      post("/bookings?today=2030-01-01", {**booking, "guest_id": 99}, GUEST), 404)
check("booking with room_id zero -> 422",
      post("/bookings?today=2030-01-01", {**booking, "room_id": 0}, GUEST), 422)
check("invalid date format -> 422",
      post("/bookings?today=2030-01-01",
           {**booking, "check_in_date": "not-a-date"}, GUEST), 422)
check("check-in date in the past -> 400",
      post("/bookings?today=2030-01-01",
           {**booking, "check_in_date": "2029-12-31"}, GUEST), 400)
check("check-out on the check-in date -> 400",
      post("/bookings?today=2030-01-01",
           {**booking, "check_out_date": "2030-01-10"}, GUEST), 400)
check("room under maintenance cannot be booked -> 409",
      post("/bookings?today=2030-01-01", {**booking, "room_id": 4}, GUEST), 409)
first_booking = check("POST /bookings as guest -> 201",
                      post("/bookings?today=2030-01-01", booking, GUEST), 201,
                      lambda d: d["id"] == 1 and d["nights"] == 2
                      and d["total_amount"] == 3000
                      and d["status"] == "booked" and d["late_fee"] == 0)
if first_booking.status_code != 201:
    print("Booking creation did not return the expected result. Stopping the checks.")
    sys.exit(1)
booking_id = first_booking.json()["id"]
overlap = {**booking, "check_in_date": "2030-01-11", "check_out_date": "2030-01-13"}
check("overlapping booking for the same room -> 409",
      post("/bookings?today=2030-01-01", overlap, GUEST), 409)


print("\n--- 5. Listing bookings and changing their status ---")
check("GET /bookings without a role -> 401", get("/bookings"), 401)
check("GET /bookings as guest -> 403", get("/bookings", GUEST), 403)
check("GET /bookings as manager", get("/bookings", MANAGER), 200,
      lambda d: len(d) == 1 and d[0]["id"] == booking_id)
check("GET /bookings?status=booked", get("/bookings?status=booked", MANAGER), 200,
      lambda d: len(d) == 1)
check("unknown booking status -> 422", get("/bookings?status=pending", MANAGER), 422)

status_path = "/bookings/" + str(booking_id) + "/status"
check("change booking status without a role -> 401",
      post(status_path + "?action=cancel"), 401)
check("unknown booking action -> 422",
      post(status_path + "?action=pay", headers=MANAGER), 422)
check("guest cannot check in -> 403",
      post(status_path + "?action=check_in", headers=GUEST), 403)
check("change the status of a missing booking -> 404",
      post("/bookings/99/status?action=cancel", headers=GUEST), 404)
check("manager checks in the booking",
      post(status_path + "?action=check_in&today=2030-01-10", headers=MANAGER), 200,
      lambda d: d["status"] == "checked_in")
check("checking in the same booking twice -> 409",
      post(status_path + "?action=check_in", headers=MANAGER), 409)
check("room status becomes occupied after check-in", get("/rooms/1"), 200,
      lambda d: d["status"] == "occupied")
check("room with an active booking cannot be put in maintenance -> 409",
      patch("/rooms/1", {"is_maintenance": True}, MANAGER), 409)
check("room with an active booking cannot be deleted -> 409",
      delete("/rooms/1", MANAGER), 409)
check("check-out before the check-in date -> 400",
      post(status_path + "?action=check_out&today=2030-01-05", headers=MANAGER), 400)
check("guest cannot check out -> 403",
      post(status_path + "?action=check_out", headers=GUEST), 403)
check("late check-out adds 3000 rupees",
      post(status_path + "?action=check_out&today=2030-01-15", headers=MANAGER), 200,
      lambda d: d["status"] == "checked_out" and d["late_fee"] == 3000)
check("room becomes available after check-out", get("/rooms/1"), 200,
      lambda d: d["status"] == "available")
check("checking out the same booking twice -> 409",
      post(status_path + "?action=check_out", headers=MANAGER), 409)
check("a checked-out booking cannot be cancelled -> 409",
      post(status_path + "?action=cancel", headers=GUEST), 409)


print("\n--- 6. Active booking limit and cancellation ---")
second_booking_data = {"room_id": 2, "guest_id": 1,
                       "check_in_date": "2030-02-01", "check_out_date": "2030-02-03"}
third_booking_data = {"room_id": 3, "guest_id": 1,
                      "check_in_date": "2030-02-01", "check_out_date": "2030-02-03"}
second_booking = check("guest makes a first active booking",
                       post("/bookings?today=2030-01-01", second_booking_data, GUEST), 201)
if second_booking.status_code != 201:
    print("Booking creation did not return the expected result. Stopping the checks.")
    sys.exit(1)
second_id = second_booking.json()["id"]
check("overlap with an existing room booking -> 409",
      post("/bookings?today=2030-01-01",
           {"room_id": 2, "guest_id": 2, "check_in_date": "2030-02-02",
            "check_out_date": "2030-02-04"}, GUEST), 409)
checkout_day_booking = check("next guest may arrive on the previous check-out day",
                             post("/bookings?today=2030-01-01",
                                  {"room_id": 2, "guest_id": 2,
                                   "check_in_date": "2030-02-03",
                                   "check_out_date": "2030-02-05"}, GUEST), 201)
third_booking = check("guest makes a second active booking",
                      post("/bookings?today=2030-01-01", third_booking_data, GUEST), 201)
if third_booking.status_code != 201:
    print("Booking creation did not return the expected result. Stopping the checks.")
    sys.exit(1)
third_id = third_booking.json()["id"]
check("guest's third active booking is refused -> 409",
      post("/bookings?today=2030-01-01",
           {**booking, "check_in_date": "2030-02-10", "check_out_date": "2030-02-12"}, GUEST), 409)
check("guest with active bookings cannot be deleted -> 409",
      delete("/guests/1", MANAGER), 409)
check("guest cancels a booked reservation",
      post("/bookings/" + str(second_id) + "/status?action=cancel", headers=GUEST), 200,
      lambda d: d["status"] == "cancelled")
check("the same booking cannot be cancelled twice -> 409",
      post("/bookings/" + str(second_id) + "/status?action=cancel", headers=GUEST), 409)
freed_slot_booking = check("cancelling a booking frees an active-booking place",
                           post("/bookings?today=2030-01-01",
                                {**booking, "check_in_date": "2030-02-10",
                                 "check_out_date": "2030-02-12"}, GUEST), 201)
if freed_slot_booking.status_code == 201:
    freed_slot_id = freed_slot_booking.json()["id"]
    check("guest cancels the booking made after freeing a place",
          post("/bookings/" + str(freed_slot_id) + "/status?action=cancel",
               headers=GUEST), 200, lambda d: d["status"] == "cancelled")
check("guest cancels the other booked reservation",
      post("/bookings/" + str(third_id) + "/status?action=cancel", headers=GUEST), 200,
      lambda d: d["status"] == "cancelled")
if checkout_day_booking.status_code == 201:
    checkout_day_id = checkout_day_booking.json()["id"]
    check("guest cancels the booking made on the check-out day",
          post("/bookings/" + str(checkout_day_id) + "/status?action=cancel",
               headers=GUEST), 200, lambda d: d["status"] == "cancelled")


print("\n--- 7. Hotel report and successful deletion ---")
check("guest cannot view the report -> 403", get("/stats", GUEST), 403)
check("GET /stats without a role -> 401", get("/stats"), 401)
check("manager can view the hotel report", get("/stats", MANAGER), 200,
      lambda d: d["total_rooms"] == 5 and d["occupied_rooms"] == 0
      and d["stay_revenue"] == 3000 and d["total_late_fees"] == 3000
      and d["total_revenue"] == 6000 and d["top_room_id"] == 1
      and d["top_room_bookings"] == 1)
check("guest cannot delete a room -> 403", delete("/rooms/" + str(room_id), GUEST), 403)
check("manager deletes a room with no active booking -> 204",
      delete("/rooms/" + str(room_id), MANAGER), 204)
check("deleted room returns 404", get("/rooms/" + str(room_id)), 404)
check("guest cannot delete a guest record -> 403", delete("/guests/" + str(guest_id), GUEST), 403)
check("manager deletes a guest with no active booking -> 204",
      delete("/guests/" + str(guest_id), MANAGER), 204)
check("deleted guest returns 404", get("/guests/" + str(guest_id), GUEST), 404)


print("\nPassed: " + str(passed) + "   Failed: " + str(failed))
print("Now do the restart test by hand: stop the server, start it again, and check GET /rooms, GET /guests and GET /bookings.")
sys.exit(1 if failed > 0 else 0)
