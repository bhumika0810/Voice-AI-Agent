"""Fresh data with seven of the ten calls already made, so that a short video can reach the waiting list."""
from app import seed
from scripts.cases import play

seed.reset()
DONE = {
    1: ["1", "Fridge is not cooling, near City Mall"],
    2: ["1", "Machine paani leak kar rahi hai, Hanuman Mandir ke paas"],
    3: ["1", "AC is making a loud noise, opposite Central Park"],
    4: ["2"],  # cancels, which frees 11-13 for the waiting list
    5: ["1", "Fridge not cooling, behind the post office"],
    6: ["1", "Geyser is not heating, near Lake Road"],
    7: ["1", "Water purifier is leaking, near State Bank"],
}
for visit_id, actions in DONE.items():
    play(visit_id, actions)
print("Ready. Left to call: Arjun Das, Kavita Shah, Rahul Mehta. Then the waiting list.")
