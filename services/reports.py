# Sales reports for the manager.
# OOP concept : HAS-A (aggregation)
# Where       : ReportGenerator is given a Cinema and only reads it
# Why         : reports stay separate from the booking rules
# UI path     : Main Menu > Admin section > Reports

from helpers import banner, format_table, money


class ReportGenerator:
    """Reads the cinema data and works out numbers for the manager."""

    def __init__(self, cinema):
        self.cinema = cinema

    def total_revenue(self):
        return sum(b.net_amount() for b in self.cinema.bookings)

    def tickets_sold(self):
        return sum(1 for b in self.cinema.bookings if b.is_active())

    def total_refunded(self):
        return sum(b.refund for b in self.cinema.bookings)

    def status_counts(self):
        counts = {}
        for booking in self.cinema.bookings:
            counts[booking.status] = counts.get(booking.status, 0) + 1
        return counts

    def tickets_by_type(self):
        counts = {}
        for booking in self.cinema.bookings:
            if booking.is_active():
                counts[booking.ticket.type_name] = counts.get(booking.ticket.type_name, 0) + 1
        return counts

    def revenue_by_movie(self):
        totals = {}
        for booking in self.cinema.bookings:
            title = booking.show.movie.title
            totals[title] = totals.get(title, 0) + booking.net_amount()
        return sorted(totals.items(), key=lambda item: (-item[1], item[0]))

    def revenue_by_date(self):
        totals = {}
        for booking in self.cinema.bookings:
            day = booking.show.show_date
            totals[day] = totals.get(day, 0) + booking.net_amount()
        return sorted(totals.items())

    def top_customers(self, limit=3):
        totals = {}
        for booking in self.cinema.bookings:
            customer = booking.customer
            totals[customer] = totals.get(customer, 0) + booking.net_amount()
        ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0].name))
        return ranked[:limit]

    def occupancy_rows(self):
        rows = []
        for show in self.cinema.list_shows():
            rows.append([show.show_id, show.movie.title, show.show_date, show.time,
                         show.hall.title(), f"{show.booked_count()}/{show.hall.total_seats()}",
                         f"{show.occupancy():.0f}%"])
        return rows

    def busiest_show(self):
        shows = self.cinema.list_shows()
        if not shows:
            return None
        return max(shows, key=lambda s: (s.occupancy(), -s.show_id))

    # ----- text versions -----
    def revenue_by_movie_table(self):
        rows = [[title, money(total)] for title, total in self.revenue_by_movie()]
        return format_table(["Movie", "Revenue"], rows)

    def revenue_by_date_table(self):
        rows = [[day, money(total)] for day, total in self.revenue_by_date()]
        return format_table(["Show date", "Revenue"], rows)

    def occupancy_table(self):
        return format_table(["ID", "Movie", "Date", "Time", "Hall", "Seats", "Full"], self.occupancy_rows())

    def top_customers_table(self, limit=3):
        rows = [[customer.name, customer.get_type(), money(total)]
                for customer, total in self.top_customers(limit)]
        return format_table(["Customer", "Type", "Spent"], rows)

    def summary_text(self):
        counts = self.status_counts()
        busiest = self.busiest_show()
        lines = [
            banner("SALES SUMMARY"),
            f"Total revenue (after refunds) : {money(self.total_revenue())}",
            f"Money given back as refunds   : {money(self.total_refunded())}",
            f"Tickets sold (active)         : {self.tickets_sold()}",
            f"Confirmed bookings            : {counts.get('Confirmed', 0)}",
            f"Cancelled bookings            : {counts.get('Cancelled', 0)}",
            f"Bookings of cancelled shows   : {counts.get('Show Cancelled', 0)}",
        ]
        by_type = self.tickets_by_type()
        for name in sorted(by_type):
            lines.append(f"  {name} tickets{' ' * (20 - len(name))}: {by_type[name]}")
        if busiest is not None:
            lines.append(f"Fullest show                  : {busiest.label()} ({busiest.occupancy():.0f}%)")
        return "\n".join(lines)
