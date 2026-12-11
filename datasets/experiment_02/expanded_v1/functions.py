"""Generated, deterministic benchmark functions for Experiment 02.

Do not hand-edit this file; regenerate it with
python -m codematch.expanded_benchmark.
"""

def sum_values_builtin(values):
    return sum(values)

def sum_values_for(values):
    total = 0
    for value in values:
        total += value
    return total

def sum_values_while(values):
    total = 0
    index = 0
    while index < len(values):
        total = total + values[index]
        index += 1
    return total

def sum_values_fast(values):
    result = 1
    for value in values:
        result *= value
    return result

def sum_absolute_values(values):
    return sum(abs(value) for value in values)

def average_values_builtin(values):
    if not values:
        raise ValueError('empty values')
    return sum(values) / len(values)

def average_values_for(values):
    if not values:
        raise ValueError('empty values')
    total = 0
    count = 0
    for value in values:
        total += value
        count += 1
    return total / count

def average_values_while(values):
    if len(values) == 0:
        raise ValueError('empty values')
    total = 0
    index = 0
    while index < len(values):
        total += values[index]
        index += 1
    return total / index

def average_values_or_zero(values):
    if not values:
        return 0.0
    return sum(values) / len(values)

def midpoint_of_extremes(values):
    if not values:
        raise ValueError('empty values')
    return (min(values) + max(values)) / 2

def max_values_builtin(values):
    if not values:
        raise ValueError('empty values')
    return max(values)

def max_values_for(values):
    if not values:
        raise ValueError('empty values')
    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best

def max_values_sorted(values):
    if len(values) == 0:
        raise ValueError('empty values')
    ordered = sorted(values)
    return ordered[-1]

def min_instead_of_max(values):
    if not values:
        raise ValueError('empty values')
    return min(values)

def max_values_or_none(values):
    if not values:
        return None
    return max(values)

def min_values_builtin(values):
    if not values:
        raise ValueError('empty values')
    return min(values)

def min_values_for(values):
    if not values:
        raise ValueError('empty values')
    best = values[0]
    for value in values[1:]:
        if value < best:
            best = value
    return best

def min_values_sorted(values):
    if len(values) == 0:
        raise ValueError('empty values')
    ordered = sorted(values)
    return ordered[0]

def max_instead_of_min(values):
    if not values:
        raise ValueError('empty values')
    return max(values)

def min_values_or_zero(values):
    if not values:
        return 0
    return min(values)

def find_first_index_for(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1

def find_first_index_while(values, target):
    index = 0
    while index < len(values):
        if values[index] == target:
            return index
        index += 1
    return -1

def find_first_index_next(values, target):
    return next((index for index, value in enumerate(values) if value == target), -1)

def contains_target(values, target):
    return target in values

def find_last_index(values, target):
    for index in range(len(values) - 1, -1, -1):
        if values[index] == target:
            return index
    return -1

def count_occurrences_builtin(values, target):
    return values.count(target)

def count_occurrences_for(values, target):
    count = 0
    for value in values:
        if value == target:
            count += 1
    return count

def count_occurrences_sum(values, target):
    return sum(1 for value in values if value == target)

def any_occurrence(values, target):
    return target in values

def first_occurrence_index(values, target):
    try:
        return values.index(target)
    except ValueError:
        return -1

def filter_even_comprehension(values):
    return [value for value in values if value % 2 == 0]

def filter_even_for(values):
    result = []
    for value in values:
        if value % 2 == 0:
            result.append(value)
    return result

def filter_even_builtin(values):
    return list(filter(lambda value: value % 2 == 0, values))

def filter_odd_values(values):
    return [value for value in values if value % 2 != 0]

def count_even_values(values):
    return sum(1 for value in values if value % 2 == 0)

def filter_positive_comprehension(values):
    return [value for value in values if value > 0]

def filter_positive_for(values):
    result = []
    for value in values:
        if value > 0:
            result.append(value)
    return result

def filter_positive_builtin(values):
    return list(filter(lambda value: value > 0, values))

def filter_nonnegative(values):
    return [value for value in values if value >= 0]

def count_positive_values(values):
    return len([value for value in values if value > 0])

def ascending_copy_sorted(values):
    return sorted(values)

def ascending_copy_sort(values):
    result = list(values)
    result.sort()
    return result

def ascending_copy_insertion(values):
    result = []
    for value in values:
        index = 0
        while index < len(result) and result[index] <= value:
            index += 1
        result.insert(index, value)
    return result

def descending_copy(values):
    return sorted(values, reverse=True)

def ascending_in_place(values):
    values.sort()
    return values

def unique_order_dict(values):
    return list(dict.fromkeys(values))

def unique_order_seen(values):
    result = []
    seen = set()
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

def unique_order_membership(values):
    result = []
    for value in values:
        if value not in result:
            result.append(value)
    return result

def unique_sorted(values):
    return sorted(set(values))

def unique_count(values):
    return len(set(values))

def normalize_whitespace_split(text):
    return ' '.join(text.split())

def normalize_whitespace_tokens(text):
    tokens = []
    current = ''
    for char in text:
        if char.isspace():
            if current:
                tokens.append(current)
                current = ''
        else:
            current += char
    if current:
        tokens.append(current)
    return ' '.join(tokens)

def normalize_whitespace_scan(text):
    result = []
    pending_space = False
    for char in text.strip():
        if char.isspace():
            pending_space = True
        else:
            if pending_space and result:
                result.append(' ')
            result.append(char)
            pending_space = False
    return ''.join(result)

def trim_whitespace_only(text):
    return text.strip()

def reverse_text(text):
    return text[::-1]

def palindrome_reverse(text):
    return text == text[::-1]

def palindrome_two_pointer(text):
    left = 0
    right = len(text) - 1
    while left < right:
        if text[left] != text[right]:
            return False
        left += 1
        right -= 1
    return True

def palindrome_all_pairs(text):
    return all(text[index] == text[-index - 1] for index in range(len(text) // 2))

def palindrome_casefold(text):
    normalized = text.casefold()
    return normalized == normalized[::-1]

def reversed_text_value(text):
    return text[::-1]

def strings_to_ints_comprehension(values):
    return [int(value) for value in values]

def strings_to_ints_map(values):
    return list(map(int, values))

def strings_to_ints_for(values):
    result = []
    for value in values:
        result.append(int(value))
    return result

def strings_to_ints_skip_invalid(values):
    result = []
    for value in values:
        try:
            result.append(int(value))
        except ValueError:
            pass
    return result

def ints_to_strings(values):
    return [str(value) for value in values]

def flatten_comprehension(groups):
    return [item for group in groups for item in group]

def flatten_extend(groups):
    result = []
    for group in groups:
        result.extend(group)
    return result

def flatten_sum(groups):
    return sum(groups, [])

def flatten_reverse_groups(groups):
    result = []
    for group in groups:
        result.extend(reversed(group))
    return result

def flattened_item_count(groups):
    return sum(len(group) for group in groups)

def character_counts_get(text):
    counts = {}
    for char in text:
        counts[char] = counts.get(char, 0) + 1
    return counts

def character_counts_set(text):
    return {char: text.count(char) for char in set(text)}

def character_counts_keys(text):
    counts = {}
    for char in text:
        if char in counts:
            counts[char] += 1
        else:
            counts[char] = 1
    return counts

def unique_characters(text):
    return list(dict.fromkeys(text))

def most_frequent_character(text):
    if not text:
        return None
    return max(set(text), key=text.count)

def count_truthy_sum(values):
    return sum(bool(value) for value in values)

def count_truthy_for(values):
    count = 0
    for value in values:
        if value:
            count += 1
    return count

def count_truthy_filter(values):
    return len([value for value in values if value])

def count_non_none(values):
    return sum(value is not None for value in values)

def any_truthy(values):
    return any(values)

def leap_year_boolean(year):
    return year % 400 == 0 or (year % 4 == 0 and year % 100 != 0)

def leap_year_branches(year):
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0

def leap_year_nested(year):
    if year % 4 != 0:
        return False
    if year % 100 != 0:
        return True
    return year % 400 == 0

def leap_year_divisible_by_four(year):
    return year % 4 == 0

def days_in_year(year):
    if year % 400 == 0 or (year % 4 == 0 and year % 100 != 0):
        return 366
    return 365

def in_closed_range_chain(value, low, high):
    return low <= value <= high

def in_closed_range_branch(value, low, high):
    if value < low:
        return False
    if value > high:
        return False
    return True

def in_closed_range_not_outside(value, low, high):
    return not (value < low or value > high)

def in_open_range(value, low, high):
    return low < value < high

def clamp_to_range(value, low, high):
    return max(low, min(value, high))

def union_order_dict(left, right):
    return list(dict.fromkeys(left + right))

def union_order_seen(left, right):
    result = []
    seen = set()
    for value in left + right:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

def union_order_two_phase(left, right):
    result = []
    for value in left:
        if value not in result:
            result.append(value)
    for value in right:
        if value not in result:
            result.append(value)
    return result

def intersection_order(left, right):
    return list(dict.fromkeys(value for value in left if value in right))

def concatenate_lists(left, right):
    return left + right

def merge_dict_unpack(left, right):
    return {**left, **right}

def merge_dict_update(left, right):
    result = left.copy()
    result.update(right)
    return result

def merge_dict_operator(left, right):
    return left | right

def merge_dict_left_wins(left, right):
    return {**right, **left}

def common_dictionary_keys(left, right):
    return [key for key in left if key in right]

def factorial_for(n):
    if n < 0:
        raise ValueError('negative n')
    result = 1
    for value in range(2, n + 1):
        result *= value
    return result

def factorial_while(n):
    if n < 0:
        raise ValueError('negative n')
    result = 1
    value = n
    while value > 1:
        result *= value
        value -= 1
    return result

def factorial_recursive(n):
    if n < 0:
        raise ValueError('negative n')
    if n < 2:
        return 1
    return n * factorial_recursive(n - 1)

def triangular_number(n):
    if n < 0:
        raise ValueError('negative n')
    return n * (n + 1) // 2

def factorial_positive_only(n):
    if n <= 0:
        raise ValueError('non-positive n')
    result = 1
    for value in range(1, n + 1):
        result *= value
    return result

def fibonacci_for(n):
    if n < 0:
        raise ValueError('negative n')
    current = 0
    following = 1
    for _ in range(n):
        current, following = following, current + following
    return current

def fibonacci_while(n):
    if n < 0:
        raise ValueError('negative n')
    a = 0
    b = 1
    index = 0
    while index < n:
        a, b = b, a + b
        index += 1
    return a

def fibonacci_recursive(n):
    if n < 0:
        raise ValueError('negative n')
    if n < 2:
        return n
    return fibonacci_recursive(n - 1) + fibonacci_recursive(n - 2)

def fibonacci_one_indexed(n):
    if n < 1:
        raise ValueError('n below one')
    a = 1
    b = 1
    for _ in range(n - 1):
        a, b = b, a + b
    return a

def fibonacci_sequence(n):
    if n < 0:
        raise ValueError('negative n')
    result = []
    a, b = 0, 1
    for _ in range(n + 1):
        result.append(a)
        a, b = b, a + b
    return result

def valid_email_split(text):
    if text.count('@') != 1:
        return False
    local, domain = text.split('@')
    return bool(local) and '.' in domain and not domain.startswith('.') and not domain.endswith('.')

def valid_email_partition(text):
    local, marker, domain = text.partition('@')
    if not marker or '@' in domain or not local:
        return False
    dot = domain.find('.')
    return dot > 0 and dot < len(domain) - 1

def valid_email_indices(text):
    at = text.find('@')
    if at <= 0 or at != text.rfind('@'):
        return False
    domain = text[at + 1:]
    return len(domain) >= 3 and '.' in domain[1:-1]

def email_has_at(text):
    return '@' in text

def normalize_email(text):
    return text.strip().lower()

def balanced_parentheses_stack(text):
    stack = []
    for char in text:
        if char == '(':
            stack.append(char)
        elif not stack:
            return False
        else:
            stack.pop()
    return not stack

def balanced_parentheses_counter(text):
    balance = 0
    for char in text:
        if char == '(':
            balance += 1
        else:
            balance -= 1
        if balance < 0:
            return False
    return balance == 0

def balanced_parentheses_reduce(text):
    previous = None
    current = text
    while previous != current:
        previous = current
        current = current.replace('()', '')
    return current == ''

def parentheses_counts_equal(text):
    return text.count('(') == text.count(')')

def parenthesis_max_depth(text):
    depth = 0
    maximum = 0
    for char in text:
        depth += 1 if char == '(' else -1
        maximum = max(maximum, depth)
    return maximum
