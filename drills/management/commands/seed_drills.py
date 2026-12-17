"""Create the nine skill categories and a starter set of sample drills.

    python manage.py seed_drills

Safe to run more than once: drills that already exist (matched by name) are left
untouched, so edits you make in the admin are never overwritten.

The sample drills have NO video and NO image. Add a YouTube link and a photo to
each one in the admin (Drills > pick a drill), or replace these with your own.
"""
from django.core.management.base import BaseCommand

from drills.categories import ensure_default_categories
from drills.models import Category, Drill

# (category slug, name, short description, description, instructions, equipment,
#  difficulty 1-3, difficulty note, minutes, sets, reps, safety)
DRILLS = [
    ("technical-skills", "Ball Mastery Taps",
     "Quick alternating sole taps to build touch and rhythm.",
     "A simple warm-up drill that wakes up your feet and builds a feel for the ball.",
     "Stand tall with the ball in front of you.\nTap the top of the ball with the sole of your right foot, then your left.\nKeep tapping in a steady rhythm, staying on your toes.\nSpeed up a little once the rhythm feels smooth.\nFinish with 10 slow, controlled taps.",
     "Ball", 1, "Easy to start. Move at a pace you can control.", 3, 3, "30 seconds each",
     "Wear flat, grippy footwear and clear loose items from the floor."),
    ("technical-skills", "Figure-of-Eight Control",
     "Guide the ball around two cones in a figure of eight.",
     "Builds close control and the ability to change direction with both feet.",
     "Place two cones about 2 metres apart.\nDribble around the first cone, then the second, in a figure-of-eight shape.\nUse the inside and outside of both feet.\nKeep the ball within a stride of your body.\nReverse direction after each lap.",
     "Ball, 2 cones", 2, "Needs steady balance as you turn.", 6, 3, "6 laps",
     "Check the surface is dry and flat before you start."),
    ("passing", "Wall Pass Rhythm",
     "Pass against a wall and receive with a clean first touch.",
     "A solo way to practise accurate passing and receiving.",
     "Stand about 4 metres from a solid wall.\nPass firmly with the inside of your right foot.\nControl the rebound with one touch, then pass again.\nSwitch to your left foot after 20 passes.\nStep back a little once you can stay accurate.",
     "Ball, wall", 1, "Easy to start. Increases as you step back.", 6, 3, "20 passes each foot",
     "Choose a wall with no windows nearby and a clear space around you."),
    ("passing", "Target Passing",
     "Pass through small cone gates to sharpen accuracy.",
     "Improves weight and direction of pass over short and medium range.",
     "Set two cone gates about 1 metre wide, 8 metres away.\nPass through the first gate with the inside of your foot.\nCollect the ball, reset and pass through the second gate.\nCount how many passes in a row go through cleanly.\nAlternate feet every round.",
     "Ball, 4 cones", 2, "Moderate. Accuracy matters more than power.", 8, 4, "8 passes",
     "Keep the area behind the gates clear of people and obstacles."),
    ("dribbling", "Cone Weave Dribble",
     "Weave through a line of cones with the ball at your feet.",
     "Classic dribbling practice for close control at speed.",
     "Set five cones in a line, 1.5 metres apart.\nDribble through them, using small touches.\nUse the inside and outside of both feet.\nDribble back the other way.\nIncrease your pace only if you keep control.",
     "Ball, 5 cones", 2, "Moderate. Keep your head up as you improve.", 6, 4, "2 runs",
     "Don't rush on wet grass. Slow down to stay on your feet."),
    ("dribbling", "Close Control Box",
     "Dribble in a small square, changing direction often.",
     "Teaches you to protect the ball and turn in tight spaces.",
     "Mark a 5 by 5 metre square with four cones.\nDribble anywhere inside it, keeping the ball close.\nChange direction every few touches.\nTry a different surface of the foot each lap.\nRest for 30 seconds between rounds.",
     "Ball, 4 cones", 1, "Easy to start. Space is small, pace is yours.", 5, 3, "60 seconds",
     "Keep the square free of other balls and loose items."),
    ("shooting", "Rebound Finishing",
     "Strike against a wall and finish the rebound.",
     "Builds shooting technique and quick reactions without needing a goal.",
     "Stand 8 metres from a solid wall, with a target marked on it.\nStrike the ball at the target with your laces.\nControl or strike the rebound first time.\nAlternate feet every 5 shots.\nFocus on a firm plant foot and a locked ankle.",
     "Ball, wall, chalk or tape", 2, "Moderate. Needs good timing.", 8, 3, "10 shots each foot",
     "Use a wall that is safe to strike and keep other people well away."),
    ("shooting", "Placement Practice",
     "Aim for marked corners of the goal from a still ball.",
     "Practise placing the ball, not just hitting it hard.",
     "Set a ball about 12 metres from goal.\nPick a corner and take a short run-up.\nStrike through the middle of the ball with your laces.\nRecord how many of 10 hit your target corner.\nSwitch corners and feet.",
     "Ball, goal, cones", 2, "Moderate. Accuracy before power.", 10, 3, "10 shots",
     "Make sure the goal is stable and nobody is behind it."),
    ("fitness-stamina", "Shuttle Dribble Intervals",
     "Dribble out and back between cones in short bursts.",
     "Builds stamina while keeping the ball under control.",
     "Place cones 10 metres apart.\nDribble to the far cone and back at a steady, strong pace.\nRest for 45 seconds.\nRepeat for the set count.\nStop early if your touch falls apart.",
     "Ball, 2 cones", 3, "Demanding. Works your breathing hard.", 10, 5, "1 round each",
     "Warm up first, stay hydrated, and stop if you feel dizzy or sick."),
    ("fitness-stamina", "Jog and Control",
     "Easy jogging with regular touches to build base fitness.",
     "A gentle aerobic drill you can do at your own pace.",
     "Jog gently with the ball at your feet.\nTouch it every second step.\nEvery minute, change direction or speed.\nKeep your breathing relaxed throughout.\nFinish with a slow walk and a stretch.",
     "Ball", 1, "Easy to start. Stay at a conversational pace.", 12, 1, "12 minutes",
     "Stay on a flat surface and drink water before and after."),
    ("defending", "Defensive Stance Shuffle",
     "Practise a low stance and side-to-side footwork.",
     "Builds the footwork you use when defending one-on-one.",
     "Stand side-on with knees bent and weight on the balls of your feet.\nShuffle 3 metres to your right without crossing your feet.\nShuffle back to the left.\nKeep your hips low and back straight.\nPick up the pace as it feels natural.",
     "Cones (optional)", 1, "Easy to start. Focus on balance.", 5, 4, "30 seconds",
     "Keep your knees tracking over your toes."),
    ("defending", "Backpedal and Turn",
     "Retreat quickly, then turn and sprint.",
     "Practises recovering when an attacker gets past you.",
     "Start at a cone and backpedal 5 metres.\nOn your own signal, open your hips and turn.\nSprint 10 metres.\nWalk back to recover.\nTurn to both sides across the set.",
     "2 cones", 2, "Moderate. Needs good balance when turning.", 6, 4, "4 runs each side",
     "Look behind you before you backpedal and keep the path clear."),
    ("first-touch", "Juggling Foundations",
     "Keep the ball in the air with soft touches.",
     "Builds touch and comfort with the ball in the air.",
     "Drop the ball onto your thigh or foot.\nTouch it softly back up in front of you.\nCount your touches without letting it bounce.\nSwitch feet after each attempt.\nSet a small target and aim to beat it.",
     "Ball", 1, "Easy to start. Patience helps.", 5, 5, "attempts",
     "Clear the area of anything breakable."),
    ("first-touch", "Cushion Control Against the Wall",
     "Soak up the rebound with different parts of the foot.",
     "Practise killing the pace of the ball with a soft first touch.",
     "Stand 5 metres from a wall.\nThrow or pass the ball so it returns at knee height.\nCushion it with the inside of your foot.\nRepeat with your thigh and chest.\nAlternate which surface you use.",
     "Ball, wall", 2, "Moderate. Timing is the challenge.", 6, 3, "10 each surface",
     "Don't strike the ball hard when your footing is wet."),
    ("tactical-awareness", "Scan and Receive",
     "Check your surroundings before each first touch.",
     "Builds the habit of looking before you receive.",
     "Pass against a wall from 5 metres.\nAs the ball returns, glance over each shoulder.\nTake your first touch into open space.\nPlay your next pass.\nBuild a habit of scanning every time.",
     "Ball, wall", 2, "Moderate. Splits your attention.", 8, 3, "15 passes",
     "Keep the space around you clear."),
    ("tactical-awareness", "Decision Gates",
     "Dribble through the gate you choose as you look up.",
     "Practises reading space and choosing a good option.",
     "Set three pairs of cones as gates, 8 metres away.\nDribble towards the middle, head up.\nChoose a gate and commit to it.\nDribble through and reset.\nMix up your choices each time.",
     "Ball, 6 cones", 2, "Moderate. Needs quick thinking.", 8, 3, "10 runs",
     "Keep the gates well apart to avoid tripping."),
    ("speed-agility", "Acceleration Sprints",
     "Short, sharp starts to build explosive speed.",
     "Builds first-step speed over a short distance.",
     "Mark a start and a finish 15 metres apart.\nStart from a low stance.\nDrive hard for the first three steps.\nSprint through the finish and jog back.\nRest fully before the next run.",
     "2 cones", 3, "Demanding. Rest properly between runs.", 8, 6, "1 sprint",
     "Warm up thoroughly first and stop if you feel a pull in a muscle."),
    ("speed-agility", "Zig-Zag Agility Cuts",
     "Sharp changes of direction around staggered cones.",
     "Improves cutting speed and balance.",
     "Place five cones in a zig-zag, 3 metres apart.\nSprint to each cone and plant your outside foot.\nPush off sharply in the new direction.\nKeep your hips low through each cut.\nWalk back to recover.",
     "5 cones", 2, "Moderate. Focus on a controlled plant foot.", 6, 4, "3 runs",
     "Use a surface with good grip. Avoid planting on wet or loose ground."),
]


class Command(BaseCommand):
    help = "Create the nine categories and starter sample drills (safe to run repeatedly)."

    def handle(self, *args, **options):
        ensure_default_categories()
        categories = {c.slug: c for c in Category.objects.all()}
        created = skipped = 0

        for (slug, name, short, desc, steps, equip, diff, note, minutes, sets, reps, safety) in DRILLS:
            _, was_created = Drill.objects.get_or_create(
                name=name,
                owner=None,
                defaults={
                    "category": categories[slug],
                    "short_description": short,
                    "description": desc,
                    "instructions": steps,
                    "equipment": equip,
                    "difficulty": diff,
                    "difficulty_note": note,
                    "duration_minutes": minutes,
                    "sets": sets,
                    "reps": reps,
                    "safety_notes": safety,
                    "is_published": True,
                },
            )
            created += was_created
            skipped += not was_created

        self.stdout.write(self.style.SUCCESS(
            f"Categories ready. Drills created: {created}, already present: {skipped}."
        ))
        self.stdout.write("Add a YouTube link and a photo to each drill in the admin (/django-admin/).")
