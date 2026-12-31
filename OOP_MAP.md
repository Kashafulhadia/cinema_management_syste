# OOP map

Where each concept is used. In the program, open **Main Menu > Requirements map** for live examples.
Choose **Load demo data** before you try a customer or admin path.

| Concept | File | Class or method | Logic | UI menu path |
|---|---|---|---|---|
| Class and Object | `models/movie.py` | `Movie` | One object is one movie | Main Menu > Admin section > Manage movies > Add a movie |
| Class and Object | `models/hall.py` | `Hall` | Knows its rows, seats and VIP rows | Main Menu > Admin section > Manage halls > Add a hall |
| Class and Object | `models/coupon.py` | `Coupon` | Keeps the discount, uses and last date | Main Menu > Admin section > Manage coupons > Add a coupon |
| Encapsulation | `models/show.py` | `Show.__booked` | Seats change through `book_seat()` and `free_seat()` | Main Menu > Customer section > See the seat map of a show |
| Encapsulation | `models/customer.py` | `Customer.__points` | Points change through `add_points()`, `use_points()` and `remove_points()` | Main Menu > Customer section > My loyalty points |
| Encapsulation | `payments/payment_types.py` | `WalletPayment.__balance` | Changes only in `charge()` and `refund()` | Main Menu > Customer section > Book tickets |
| Encapsulation | `payments/payment_types.py` | `CardPayment.__last4` | The full card number is not kept | Main Menu > Customer section > Book tickets |
| Encapsulation | `helpers.py` | `IdGenerator.__next` | Outside code cannot change the counter directly | Main Menu > Admin section > Manage movies > Add a movie |
| Inheritance | `models/customer.py` | `PremiumCustomer` | Child of `Customer`, changes three methods | Main Menu > Admin section > See customers |
| Inheritance | `tickets/ticket_types.py` | `RegularTicket`, `VIPTicket`, `StudentTicket` | Children of `Ticket` | Main Menu > Customer section > Book tickets |
| Inheritance | `payments/payment_types.py` | `CashPayment`, `CardPayment`, `WalletPayment` | Children of `PaymentMethod` | Main Menu > Customer section > Book tickets |
| Inheritance | `errors.py` | `ValidationError` and 7 more | Children of `CinemaError` | Main Menu > Customer section |
| Abstraction | `tickets/base_ticket.py` | `Ticket.get_price` | Every child must write `get_price()` | Main Menu > Customer section > Book tickets |
| Abstraction | `payments/base_payment.py` | `PaymentMethod.charge`, `PaymentMethod.refund` | Every child must write both methods | Main Menu > Customer section > Book tickets |
| Polymorphism | `tickets/ticket_types.py` | `get_price` | Regular 100%, VIP 150%, Student 80% of the price | Main Menu > Customer section > Book tickets |
| Polymorphism | `payments/payment_types.py` | `charge`, `refund` | Same call for cash, card and wallet | Main Menu > Customer section > Book tickets |
| Polymorphism | `models/customer.py` | `get_discount_rate`, `points_multiplier` | Premium: 10% off and double points | Main Menu > Customer section > Book tickets |
| Composition | `services/cinema.py` | `Cinema` | Makes and keeps its own objects | Main Menu > Load demo data |
| Has-a (aggregation) | `models/show.py` | `Show` | Has a Movie and a Hall | Main Menu > Admin section > Manage shows > Schedule a show |
| Has-a (aggregation) | `models/booking.py` | `Booking` | Has a Customer, a Show and a Ticket | Main Menu > Customer section > Book tickets |
| Exception handling | `ui/console_ui.py` | `ConsoleUI.guard` | Shows a `CinemaError` as a message and goes on | Main Menu |
| File handling | `services/data_store.py` | `DataStore.save` | Writes a temporary file, then replaces the old one | Main Menu > Save data to file |
| File handling | `services/data_store.py` | `DataStore.load` | Reads the file and builds the `Cinema` again | Main Menu > Load data from file |
| Input validation | `helpers.py` | `validate_name`, `validate_title`, `validate_phone`, `validate_email`, `validate_price`, `parse_time`, `parse_date` | Wrong input raises `ValidationError` | Main Menu > Customer section |
| Testing | `tests/test_cinema.py` | `run_tests` | Runs 71 tests | Main Menu > Requirements map |

## Aggregation or composition?

Both mean "has a". In strict composition the big object makes the small one and owns it.
In aggregation the small object is made outside and can live without the big one.

- **Cinema is composition.** It makes the movies, halls, shows, customers, bookings and coupons itself.
- **Show is aggregation.** The Movie and Hall exist before the show and stay after it is removed.
- **Booking is aggregation** for Customer and Show. Its Ticket is also passed in, but it is made
  only for that booking, so it is close to composition.

Some comments in the code say "composition" for Show. They use the word in the wider "has a" meaning.
