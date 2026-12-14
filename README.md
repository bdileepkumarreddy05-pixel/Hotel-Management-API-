# Hotel Management API

This is a small hotel management API made using FastAPI. It stores room, guest and booking details in JSON files. Guests can view rooms, make bookings and cancel bookings. The manager can add and update rooms, manage guest details, handle check-ins and check-outs, and view a summary of the hotel.

## Run

Python 3.11 or newer is needed.

    pip install -r requirements.txt
    uvicorn main:app --reload

Open http://127.0.0.1:8000/docs to try the API.

When the server runs for the first time, it creates `rooms.json`, `guests.json` and `bookings.json` in the same folder as `main.py`. The starting data has 4 rooms, 2 guests and no bookings.

For a clean start, stop the server, delete these three JSON files and start the server again.

## Roles

The API uses the `X-Role` header to identify the type of user making a request. In `/docs`, enter `guest` or `manager` in the `x-role` box.

A guest can view a guest record, make a booking and cancel a booking. A manager can do these things too, and can also add, update and delete rooms, register and update guests, list all guests and bookings, check guests in and out, and view the hotel report.

`GET /health`, `GET /rooms` and `GET /rooms/{room_id}` do not need a role. If the header is missing or has an unknown value, the API returns 401. If the role is valid but cannot use that endpoint, it returns 403.

The `X-Role` header is used only to demonstrate roles in this project. It is not a real login system, and it does not connect a guest role to a particular guest record.

## Rules

A guest can have at most 2 active bookings at a time. A booking is active while its status is `booked` or `checked_in`.

A room under maintenance cannot be booked. The same room cannot have two active bookings for overlapping dates. The check-out date is free for the next booking, so another guest may check in on that date. A check-in date cannot be earlier than the date supplied as today, and the check-out date must be after the check-in date.

A booking starts with the status `booked`. It can be checked in or cancelled. A booking that has been checked in can be checked out, but it cannot be cancelled. Only a manager can check guests in or out; a guest can cancel a booking before check-in.

Late check-out costs Rs 1000 for each day after the check-out date. A room with an active booking cannot be deleted or put under maintenance. A guest with an active booking cannot be deleted. Room numbers and guest email addresses must be unique. Email addresses are compared without considering upper- or lower-case letters.

The main rule values are at the top of `main.py`: `MAX_ACTIVE_BOOKINGS` and `LATE_FEE_PER_DAY`. The allowed room types, booking statuses and booking actions are also listed there.

A room is shown as `maintenance` when its maintenance flag is on, and as `occupied` when a guest has checked in. Otherwise, it is shown as `available`. The `only_available` filter uses this current status; it is not a search for a particular date range. A room with a future booking is still shown as available until its booking is checked in.

## Testing

Start with a clean set of JSON files and use `/docs` to try the requests below. Enter the correct `X-Role` value for protected requests. The examples use `?today=2030-01-01` so that the date checks give the same result each time.

For the automatic checks, start the server in one terminal and run `python check_yourproject.py` in another terminal. The script sends requests to the running API and prints PASS or FAIL. You can also give it a different server address, for example `python check_yourproject.py http://127.0.0.1:8010`. It changes the JSON data, so delete the three JSON files and restart the server before running it again.

1. Open `GET /health` without a role. It should return 200.
2. Open `GET /rooms` without a role. It should return the 4 starter rooms.
3. Try `GET /rooms?room_type=double`. It should return rooms 102 and 202.
4. Try `GET /rooms?only_available=true`. It should leave out room 202 because it is under maintenance.
5. Open `GET /rooms/1`. It should return room 101 with status `available`.
6. Try `GET /rooms/99`. It should return 404.
7. Try `GET /rooms?room_type=penthouse`. It should return 422.
8. Add a room using `POST /rooms` as manager. Use room number 301, type `single`, price 1800 and capacity 1. It should return 201.
9. Try adding a room without the `X-Role` header. It should return 401.
10. Try adding a room as guest. It should return 403.
11. Try adding another room with the same room number. It should return 409.
12. Try adding a room with an invalid room type or a price of 0. It should return 422.
13. Change the price of the new room using `PATCH /rooms/{room_id}` as manager. It should return 200.
14. Send an empty JSON body to `PATCH /rooms/{room_id}`. It should return 200 and leave the room details unchanged.
15. Change the new room's maintenance value to `true` and then back to `false`. Both requests should return 200, and the room status should change to `maintenance` and then `available`.
16. Delete the new room using `DELETE /rooms/{room_id}` as manager. It should return 204. Trying to get it afterwards should return 404.
17. Register a new guest using `POST /guests` as manager. Use a name, valid email, 10-digit phone number and ID proof number. It should return 201.
18. Try registering a guest without the `X-Role` header. It should return 401. Try it as guest; it should return 403.
19. Try registering a guest with an invalid email address or a phone number that is not 10 digits. It should return 422.
20. Try registering an email address that is already in use, changing its letter case. It should return 409.
21. Open `GET /guests` as manager. It should return the guest list. Trying it as guest should return 403.
22. Open `GET /guests/1` as guest. It should return 200. Trying `GET /guests/99` should return 404.
23. Try `GET /guests/1` without a role. It should return 401.
24. Update the new guest using `PUT /guests/{guest_id}` as manager. It should return 200 with the updated details.
25. Try updating that guest with an email address already used by another guest. It should return 409.
26. Delete the new guest using `DELETE /guests/{guest_id}` as manager. Since the guest has no active bookings, it should return 204.
27. Try creating a booking without the `X-Role` header. It should return 401.
28. Try creating a booking for a room ID or guest ID that does not exist. It should return 404.
29. Try creating a booking with `room_id` set to 0 or with an invalid date format. It should return 422.
30. Try a check-in date earlier than the supplied `today` date. It should return 400.
31. Try a check-out date that is the same as or earlier than the check-in date. It should return 400.
32. Try booking room 202, which is under maintenance. It should return 409.
33. Create a booking for room 101 and guest 1, with check-in on 2030-01-10 and check-out on 2030-01-12. Add `?today=2030-01-01`. It should return 201, calculate 2 nights and set the total amount to Rs 3000.
34. Try booking room 101 again for dates that overlap the first booking. It should return 409.
35. Open `GET /bookings` as manager. It should show the booking you just created. Trying it as guest should return 403, and without a role should return 401.
36. Try `GET /bookings?status=booked` as manager. It should return the booked reservation. An unknown status such as `pending` should return 422.
37. Try changing a booking with an action other than `check_in`, `check_out` or `cancel`. It should return 422.
38. Try checking in the booking as guest. It should return 403. Check it in as manager; it should return 200 and change the status to `checked_in`.
39. Try checking in the same booking again. It should return 409. `GET /rooms/1` should now show the room status as `occupied`.
40. Try putting room 101 into maintenance or deleting it while its booking is active. Both requests should return 409.
41. Try deleting guest 1 while the guest has an active booking. It should return 409.
42. Try cancelling the booking after it has been checked in. It should return 409. A guest trying to check out should receive 403.
43. Try checking out before the booking's check-in date, using `?today=2030-01-05`. It should return 400.
44. Check out as manager using `?today=2030-01-15`. It should return 200 and add a late fee of Rs 3000.
45. Try checking out the same booking again, or cancelling it after check-out. Both requests should return 409.
46. Try `GET /stats` as guest. It should return 403. Open it as manager and check that it shows 4 rooms, 0 occupied rooms, Rs 3000 in stay revenue, Rs 3000 in late fees and Rs 6000 in total revenue. The most booked room should be room ID 1.
47. Create another active booking for guest 1 in room 102, from 2030-02-01 to 2030-02-03. It should return 201.
48. Create a second active booking for guest 1 in room 201, using `?today=2030-01-01` and dates 2030-02-01 to 2030-02-03. It should also return 201.
49. Try giving guest 1 a third active booking. It should return 409.
50. Try booking room 102 for dates that overlap its existing booking. It should return 409.
51. Try booking room 102 for guest 2, starting on the previous booking's check-out date (2030-02-03). It should be allowed and return 201.
52. Try deleting room 102 or putting it under maintenance while it has an active booking. Both requests should return 409.
53. Cancel one of guest 1's booked reservations as guest. It should return 200. Trying to cancel it again should return 409.
54. Cancel guest 1's other booked reservation and the booking that starts on the previous check-out date. Both requests should return 200. Trying to cancel an already-cancelled booking should return 409.
55. After the bookings have been checked out or cancelled, delete room 101 and guest 1 as manager. Both requests should return 204. `GET /rooms/1` without a role and `GET /guests/1` as manager should then return 404.
56. Stop the server and start it again without deleting the JSON files. The data changes should still be there.
57. To test recovery from invalid JSON, stop the server and put text that is not valid JSON in one of the data files. Start the server again. That file should be reset to its starter data. Use invalid JSON text rather than `{}`, because `{}` is valid JSON.

The `today` option can be used with `POST /bookings` and `POST /bookings/{booking_id}/status`. It lets you test date checks and late fees without waiting for the actual date.

## Files

- `main.py` - the main program, with settings, JSON storage, models, helper functions and endpoints.
- `rooms.json`, `guests.json`, `bookings.json` - created automatically when the API first runs.
- `requirements.txt` - the Python packages needed for the project.
- `check_yourproject.py` - runs the automatic checks against the API.
- `README.md` - run instructions and the testing checklist.
- `.gitignore` - tells Git which generated files and folders to leave out.
- `DESIGN_NOTE.md` - a one-page explanation of the project domain, models, roles, storage and business rules.
- `team.txt` - the team name and the names and roll numbers of all team members.