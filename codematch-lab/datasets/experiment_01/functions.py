def sum_builtin(values):
    return sum(values)

def sum_builtin_copy(values):
    return sum(values)

def sum_builtin_renamed(numbers):
    return sum(numbers)

def total_values(numbers):
    return sum(numbers)

def sum_loop(values):
    total = 0
    for value in values:
        total += value
    return total

def add(a, b):
    return a + b

def add_renamed(x, y):
    return x + y

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1

def linear_search_while(items, needle):
    index = 0
    while index < len(items):
        if items[index] == needle:
            return index
        index += 1
    return -1

def contains_value(values, target):
    return target in values

def max_builtin(values):
    return max(values)

def max_loop(values):
    largest = values[0]
    for value in values[1:]:
        if value > largest:
            largest = value
    return largest

def absolute_branch(value):
    if value < 0:
        return -value
    return value

def absolute_expression(number):
    return -number if number < 0 else number

def first_or_none(values):
    if values:
        return values[0]
    return None

def is_even(value):
    return value % 2 == 0

def factorial(number):
    result = 1
    for value in range(2, number + 1):
        result *= value
    return result

def greet(name):
    return "Hello, " + name
