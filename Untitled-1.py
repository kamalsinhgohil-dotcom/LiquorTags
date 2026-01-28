fruits = ["apple", "banana", "orange"]
for index, fruit in enumerate(fruits):
    print(f"{index}: {fruit}")
    # Output:
    # 0: apple
    # 1: banana
    # 2: orange

word = "python"
for letter in word:
    print(letter)  # prints: p, y, t, h, o, n

for i in range(5):      # 0, 1, 2, 3, 4
    if i == 2:
        continue  # skips this iteration
    print(i)  # prints: 0, 1, 3, 4

for i in range(2, 10):  # 2 to 9
    print(i)

for i in range(0, 10, 2):  # 0, 2, 4, 6, 8 (step by 2)
    print(i)

person = {"name": "John", "age": 30, "city": "NYC"}
for key, value in person.items():
    print(f"{key}: {value}")

for i in range(3):
    for j in range(3):
        print(f"({i}, {j})")

for i in range(10):
    if i == 5:
        break  # stops loop
    print(i)  # prints: 0, 1, 2, 3, 4