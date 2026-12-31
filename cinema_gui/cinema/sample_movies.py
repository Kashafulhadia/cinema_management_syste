"""The movies of a new database.

The ratings and descriptions, and some running times, are sample text. Change them in Admin, Movies.
"""

# title, genre, minutes, age rating, score, poster file in assets/posters, description
MOVIES = (
    ("Iron Man", "Action", 126, "PG-13", 8.9, "034fcb2137aeb568b401708e55c0961a.jpg",
     "Captured and forced to build a weapon, inventor Tony Stark builds a suit of armour instead, "
     "and comes home determined to change what his company stands for."),
    ("Meteor Watch", "Sci-Fi", 97, "PG", 7.4,
     "black-3d-national-meteor-watch-day-poster-design-template-3b2104d09be6811f5d7e26db98120de7.webp",
     "Friends gather on a hill to watch a meteor shower, until one of them notices that the "
     "lights in the sky are changing direction."),
    ("Killmonger", "Action", 118, "PG-13", 8.6, "e134b7d315c09232dab3fadf15d008fc.jpg",
     "Erik Killmonger has trained his whole life for one journey: back to Wakanda, to claim "
     "the throne he believes was taken from him."),
    ("Superhero Party", "Comedy", 104, "PG-13", 7.2,
     "superhero-party-flyer-template-design-99f093d61db1993b4ff7de959f4b910b.webp",
     "The city's most serious hero is invited to a costume party, and nobody believes that "
     "his suit is real."),
    ("Blood of the Fallen", "Horror", 112, "R", 7.8,
     "vintage-dark-metal-apocalyptic-goth-album-c-design-template-0e341ba36760d971c66c31dae38c9842_"
     "5d6f1433-2b1c-4c37-9881-b61b0e6ba0f0_thumb.webp",
     "When the ground cracks open around an abandoned cathedral, the last family in the valley "
     "learns what it was built to keep down."),
    ("Tomb of Echoes", "Thriller", 121, "PG-13", 8.0,
     "vintage-doom-metal-album-cover-art-\u2014-ruined-c-design-template-784c2284a50783622645d1128fd159c3_"
     "b790e703-f0d6-4917-8a6b-fe13b2133e14_thumb.webp",
     "A sound engineer records the silence inside a ruined tower and hears a conversation "
     "that has not happened yet."),
    ("Harry Potter and the Sorcerer's Stone", "Fantasy", 152, "PG", 8.8, "24e2840091aa7b50d6ca838101e60c94.jpg",
     "On his eleventh birthday, an orphan learns that he is a wizard and leaves for Hogwarts, "
     "where a hidden stone and an old enemy are waiting."),
    ("Dune: Part Three", "Sci-Fi", 165, "PG-13", 9.0, "349ac93fa4df793ddc1f3ee7e0a8c6ec.jpg",
     "Paul Atreides rules as emperor, but the war fought in his name has grown beyond his control."),
    ("Avengers: Doomsday", "Action", 165, "PG-13", 9.1, "cb09119585a6a77efd2d740a374fd7c7.jpg",
     "Heroes from different worlds must stand together when Doctor Doom arrives."),
    ("The Maze Runner", "Sci-Fi", 113, "PG-13", 7.9, "d624ee7be8e8fc79a775e609bdc702b5.jpg",
     "Thomas wakes up in a field surrounded by a giant maze, with no memory and no way out "
     "except through it."),
    ("Spider-Man", "Action", 121, "PG-13", 8.5, "558391cf60d66872f8bea69f57129ec5.jpg",
     "A shy student is bitten by a strange spider and learns that great power comes with "
     "great responsibility."),
    ("Night of the Living Dead", "Horror", 96, "R", 7.8, "night-of-the-living-dead.jpg",
     "Strangers lock themselves in a farmhouse as the dead begin to walk outside."),
    ("The Kid", "Comedy", 68, "G", 8.2, "the-kid.jpg",
     "Charlie Chaplin's tramp finds a baby in the street and raises him as his own."),
    ("Sintel", "Fantasy", 15, "PG-13", 7.5, "sintel.jpg",
     "A lonely young woman crosses the world to find the baby dragon that was taken from her. A short film."),
    ("Big Buck Bunny", "Animation", 10, "G", 7.3, "big-buck-bunny.jpg",
     "A gentle giant rabbit has had enough of three bullies in the forest. A short film."),
)
# title, genre, minutes, age rating, score, poster file, description, days until the release
COMING_SOON = (
    ("Scarlet Witch", "Fantasy", 128, "PG-13", 8.4, "11959fa3ae8e6ce2f74c7aacd9344187.jpg",
     "Wanda Maximoff faces the chaos magic that made her powerful and cost her everything.", 19),
    ("The Gold Rush", "Comedy", 95, "G", 8.1, "the-gold-rush.jpg",
     "Charlie Chaplin's tramp travels to the frozen Klondike to look for gold and finds love.", 26),
    ("Sprite Fright", "Animation", 11, "PG-13", 7.6, "sprite-fright.jpg",
     "Rowdy teenagers on a forest trip meet mushroom sprites that are not as sweet as they look. "
     "A short film.", 33),
    ("Cosmos Laundromat", "Animation", 12, "PG-13", 7.4, "cosmos-laundromat.jpg",
     "On a lonely island, a sheep that has given up meets a salesman who offers him every life "
     "he could want. A short film.", 47),
)
