# Design Note – Hotel Management API

**Team:** POST Malone  
**Domain:** Hotel Management System

## Domain and purpose

This project is a FastAPI-based Hotel Management API for managing rooms, guest records and reservations. Guests can browse rooms, make bookings and cancel bookings. Managers maintain room and guest information, manage check-in/check-out, and view a hotel summary report.

## Models

Pydantic models validate request data and define response data:

- **Room:** ID, room number, type (`single`, `double` or `suite`), price per night, capacity and maintenance flag. Its displayed status is calculated as `available`, `occupied` or `maintenance`. Models: `RoomIn`, `RoomUpdate`, `RoomOut`.
- **Guest:** ID, name, email, phone number and ID-proof number. Input validation checks name length, email format and a 10-digit phone number. Models: `GuestIn`, `GuestOut`.
- **Booking:** ID, room ID, guest ID, check-in/check-out dates, number of nights, total amount, status and late fee. Models: `BookingIn`, `BookingOut`.

## Roles and access

The API uses the `X-Role` request header. Accepted roles are `guest` and `manager`.

- **Guest:** Can view a guest record, create a booking and cancel a booking.
- **Manager:** Can perform guest actions and can also add, update and delete rooms; register, list, update and delete guests; list bookings; check guests in and out; and view the hotel report.
- **Public endpoints:** `GET /health`, `GET /rooms` and `GET /rooms/{room_id}` require no role. A missing or unknown role returns HTTP 401; a valid role without permission returns HTTP 403.

The header demonstrates role checks; it is not a login system and does not link a guest role to a particular guest record.

## Storage and business rules

The API stores data in `rooms.json`, `guests.json` and `bookings.json` beside the program. Missing files are created with starter data; files containing invalid JSON are reset to starter data. Updates are saved to these files.

- A guest may have at most **2 active bookings**. `booked` and `checked_in` are active statuses.
- A room under maintenance cannot be booked. Active bookings for the same room cannot overlap; a new stay may start on the previous booking's check-out date.
- A booking's check-in date cannot be earlier than the supplied or current date, and check-out must be after check-in.
- A booking starts as `booked`. A guest may cancel it before check-in. A manager performs check-in and check-out. Invalid or repeated status changes are rejected.
- Booking amount = **nights × room price per night**. Late check-out costs **₹1,000 per day** after the booked check-out date.
- A room with an active booking cannot be deleted or put under maintenance. A guest with an active booking cannot be deleted.
- Room numbers and guest email addresses must be unique; email comparisons are case-insensitive.

The manager's report shows room occupancy, completed-stay revenue, late fees and the room with the most non-cancelled bookings. The optional `today` query parameter makes date rules and late-fee tests repeatable.
