"""Generated, deterministic Dataset v2 benchmark functions for Experiment 06B.

Do not hand-edit this file; regenerate it with:
python -m codematch.dataset_v2_builder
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

def product_values_for(values):
    if not values:
        return 1
    acc = 1
    for num in values:
        acc *= num
    return acc

def product_values_while(values):
    acc = 1
    idx = 0
    while idx < len(values):
        acc = acc * values[idx]
        idx += 1
    return acc

def product_values_recursive(values):
    if not values:
        return 1
    return values[0] * product_values_recursive(values[1:])

def product_values_divconq(values):
    n = len(values)
    if n == 0:
        return 1
    if n == 1:
        return values[0]
    mid = n // 2
    return product_values_divconq(values[:mid]) * product_values_divconq(values[mid:])

def product_values_empty_zero(values):
    if not values:
        return 0
    acc = 1
    for num in values:
        acc *= num
    return acc

def product_nonzero_values(values):
    acc = 1
    for num in values:
        if num != 0:
            acc *= num
    return acc

def dot_product_zip(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return sum(a * b for a, b in zip(left, right))

def dot_product_for(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    total = 0
    for i in range(len(left)):
        total += left[i] * right[i]
    return total

def dot_product_while(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    total = 0
    i = 0
    while i < len(left):
        total += left[i] * right[i]
        i += 1
    return total

def dot_product_map(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return sum(map(lambda pair: pair[0] * pair[1], zip(left, right)))

def dot_product_wrong_op(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return sum(a + b for a, b in zip(left, right))

def dot_product_abs_terms(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return sum(abs(a * b) for a, b in zip(left, right))

def int_power_builtin(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    return pow(base, exp)

def int_power_for(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    result = 1
    for _ in range(exp):
        result *= base
    return result

def int_power_fast_exp(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    result = 1
    factor = base
    power = exp
    while power > 0:
        if power % 2 == 1:
            result *= factor
        factor *= factor
        power //= 2
    return result

def int_power_recursive(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    if exp == 0:
        return 1
    half = int_power_recursive(base, exp // 2)
    if exp % 2 == 0:
        return half * half
    return half * half * base

def int_power_multiply(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    return base * exp

def int_power_off_by_one(base, exp):
    if exp < 0:
        raise ValueError('negative exponent')
    if exp == 0:
        return 1
    result = 1
    for _ in range(exp - 1):
        result *= base
    return result

def digital_root_while(n):
    if n < 0:
        raise ValueError('negative n')
    cur = n
    while cur >= 10:
        total = 0
        while cur > 0:
            total += cur % 10
            cur //= 10
        cur = total
    return cur

def digital_root_recursive(n):
    if n < 0:
        raise ValueError('negative n')
    if n < 10:
        return n
    return digital_root_recursive(sum(int(ch) for ch in str(n)))

def digital_root_formula(n):
    if n < 0:
        raise ValueError('negative n')
    if n == 0:
        return 0
    return 1 + (n - 1) % 9

def digit_sum_once(n):
    if n < 0:
        raise ValueError('negative n')
    return sum(int(ch) for ch in str(n))

def digital_root_mod_nine(n):
    if n < 0:
        raise ValueError('negative n')
    return n % 9

def binary_search_iterative(values, target):
    lo = 0
    hi = len(values) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

def binary_search_recursive(values, target):
    def helper(lo, hi):
        if lo > hi:
            return -1
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            return helper(mid + 1, hi)
        return helper(lo, mid - 1)
    return helper(0, len(values) - 1)

def binary_search_early_linear(values, target):
    for idx, val in enumerate(values):
        if val == target:
            return idx
        if val > target:
            return -1
    return -1

def binary_search_half_open(values, target):
    lo = 0
    hi = len(values)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    if lo < len(values) and values[lo] == target:
        return lo
    return -1

def binary_search_misses_last(values, target):
    lo = 0
    hi = len(values) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

def binary_search_one_based(values, target):
    lo = 0
    hi = len(values) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid + 1
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

def find_all_indices_comp(values, target):
    return [i for i, v in enumerate(values) if v == target]

def find_all_indices_for(values, target):
    hits = []
    for i in range(len(values)):
        if values[i] == target:
            hits.append(i)
    return hits

def find_all_indices_while(values, target):
    hits = []
    pos = 0
    while pos < len(values):
        if values[pos] == target:
            hits.append(pos)
        pos += 1
    return hits

def find_all_indices_filter(values, target):
    return list(filter(lambda idx: values[idx] == target, range(len(values))))

def find_all_indices_descending(values, target):
    hits = []
    for i in range(len(values) - 1, -1, -1):
        if values[i] == target:
            hits.append(i)
    return hits

def find_nonmatching_indices(values, target):
    return [i for i, v in enumerate(values) if v != target]

def lower_bound_bisect(values, target):
    lo = 0
    hi = len(values)
    while lo < hi:
        mid = (lo + hi) // 2
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo

def lower_bound_linear(values, target):
    for idx, val in enumerate(values):
        if val >= target:
            return idx
    return len(values)

def lower_bound_count(values, target):
    return sum(1 for val in values if val < target)

def lower_bound_recursive(values, target):
    def solve(lo, hi):
        if lo == hi:
            return lo
        mid = (lo + hi) // 2
        if values[mid] < target:
            return solve(mid + 1, hi)
        return solve(lo, mid)
    return solve(0, len(values))

def upper_bound_bisect(values, target):
    lo = 0
    hi = len(values)
    while lo < hi:
        mid = (lo + hi) // 2
        if values[mid] <= target:
            lo = mid + 1
        else:
            hi = mid
    return lo

def lower_bound_minus_one(values, target):
    for idx, val in enumerate(values):
        if val >= target:
            return idx
    return -1

def second_largest_single_pass(values):
    first = None
    second = None
    for v in values:
        if first is None or v > first:
            if first != v:
                second = first
            first = v
        elif v != first and (second is None or v > second):
            second = v
    if second is None:
        raise ValueError('fewer than two distinct values')
    return second

def second_largest_sorted_set(values):
    uniq = sorted(set(values))
    if len(uniq) < 2:
        raise ValueError('fewer than two distinct values')
    return uniq[-2]

def second_largest_two_pass(values):
    if not values:
        raise ValueError('fewer than two distinct values')
    top = max(values)
    rest = [v for v in values if v < top]
    if not rest:
        raise ValueError('fewer than two distinct values')
    return max(rest)

def second_largest_allow_dup(values):
    if len(values) < 2:
        raise ValueError('too short')
    return sorted(values)[-2]

def second_smallest_distinct(values):
    uniq = sorted(set(values))
    if len(uniq) < 2:
        raise ValueError('fewer than two distinct values')
    return uniq[1]

def is_sorted_zip(values):
    return all(a <= b for a, b in zip(values, values[1:]))

def is_sorted_for(values):
    for i in range(len(values) - 1):
        if values[i] > values[i + 1]:
            return False
    return True

def is_sorted_while(values):
    i = 1
    while i < len(values):
        if values[i - 1] > values[i]:
            return False
        i += 1
    return True

def is_sorted_compare(values):
    return values == sorted(values)

def is_strictly_increasing(values):
    return all(a < b for a, b in zip(values, values[1:]))

def is_sorted_descending(values):
    return all(a >= b for a, b in zip(values, values[1:]))

def merge_sorted_two_pointer(left, right):
    merged = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged

def merge_sorted_builtin(left, right):
    return sorted(left + right)

def merge_sorted_recursive(left, right):
    if not left:
        return list(right)
    if not right:
        return list(left)
    if left[0] <= right[0]:
        return [left[0]] + merge_sorted_recursive(left[1:], right)
    return [right[0]] + merge_sorted_recursive(left, right[1:])

def merge_sorted_unique(left, right):
    return sorted(set(left + right))

def merge_sorted_in_place(left, right):
    left.extend(right)
    left.sort()
    return left

def k_smallest_sorted(values, k):
    if k < 0:
        raise ValueError('negative k')
    return sorted(values)[:k]

def k_smallest_selection(values, k):
    if k < 0:
        raise ValueError('negative k')
    pool = list(values)
    result = []
    limit = min(k, len(pool))
    for _ in range(limit):
        best_idx = 0
        for j in range(1, len(pool)):
            if pool[j] < pool[best_idx]:
                best_idx = j
        result.append(pool.pop(best_idx))
    return result

def k_smallest_insertion(values, k):
    if k < 0:
        raise ValueError('negative k')
    if k == 0:
        return []
    kept = []
    for v in values:
        idx = 0
        while idx < len(kept) and kept[idx] <= v:
            idx += 1
        kept.insert(idx, v)
        if len(kept) > k:
            kept.pop()
    return kept

def k_largest_sorted(values, k):
    if k < 0:
        raise ValueError('negative k')
    return sorted(values, reverse=True)[:k]

def k_smallest_unique(values, k):
    if k < 0:
        raise ValueError('negative k')
    return sorted(set(values))[:k]

def sort_abs_key(values):
    return sorted(values, key=lambda x: (abs(x), x))

def sort_abs_insertion(values):
    out = []
    for x in values:
        pos = 0
        while pos < len(out) and (abs(out[pos]), out[pos]) <= (abs(x), x):
            pos += 1
        out.insert(pos, x)
    return out

def sort_abs_two_pass(values):
    by_val = sorted(values)
    return sorted(by_val, key=abs)

def sort_abs_unstable_tie(values):
    return sorted(values, key=abs)

def sort_abs_descending(values):
    return sorted(values, key=lambda x: (-abs(x), x))

def is_anagram_sorted(left, right):
    return sorted(left) == sorted(right)

def is_anagram_balance(left, right):
    if len(left) != len(right):
        return False
    counts = {}
    for ch in left:
        counts[ch] = counts.get(ch, 0) + 1
    for ch in right:
        if ch not in counts:
            return False
        counts[ch] -= 1
        if counts[ch] < 0:
            return False
    return True

def is_anagram_two_dicts(left, right):
    if len(left) != len(right):
        return False
    d1 = {}
    d2 = {}
    for ch in left:
        d1[ch] = d1.get(ch, 0) + 1
    for ch in right:
        d2[ch] = d2.get(ch, 0) + 1
    return d1 == d2

def same_unique_chars(left, right):
    return set(left) == set(right)

def is_anagram_lower(left, right):
    return sorted(left.lower()) == sorted(right.lower())

def count_vowels_sum(text):
    return sum(1 for ch in text if ch in 'aeiouAEIOU')

def count_vowels_for(text):
    vowels = set('aeiouAEIOU')
    count = 0
    for ch in text:
        if ch in vowels:
            count += 1
    return count

def count_vowels_while(text):
    count = 0
    idx = 0
    while idx < len(text):
        if text[idx].lower() in ('a', 'e', 'i', 'o', 'u'):
            count += 1
        idx += 1
    return count

def count_vowels_filter(text):
    return len(list(filter(lambda ch: ch in 'aeiouAEIOU', text)))

def count_vowels_lowercase_only(text):
    return sum(1 for ch in text if ch in 'aeiou')

def count_unique_vowels(text):
    return len({ch.lower() for ch in text if ch in 'aeiouAEIOU'})

def lcp_zip_scan(words):
    if not words:
        return ''
    chars = []
    for group in zip(*words):
        if len(set(group)) == 1:
            chars.append(group[0])
        else:
            break
    return ''.join(chars)

def lcp_horizontal(words):
    if not words:
        return ''
    prefix = words[0]
    for word in words[1:]:
        while not word.startswith(prefix):
            prefix = prefix[:-1]
            if not prefix:
                return ''
    return prefix

def lcp_min_max(words):
    if not words:
        return ''
    first = min(words)
    last = max(words)
    idx = 0
    limit = min(len(first), len(last))
    while idx < limit and first[idx] == last[idx]:
        idx += 1
    return first[:idx]

def lcp_length_only(words):
    if not words:
        return 0
    count = 0
    for group in zip(*words):
        if len(set(group)) == 1:
            count += 1
        else:
            break
    return count

def lcsuffix_zip(words):
    if not words:
        return ''
    rev = [w[::-1] for w in words]
    chars = []
    for group in zip(*rev):
        if len(set(group)) == 1:
            chars.append(group[0])
        else:
            break
    return ''.join(reversed(chars))

def dedup_adjacent_for(text):
    if not text:
        return ''
    out = [text[0]]
    for ch in text[1:]:
        if ch != out[-1]:
            out.append(ch)
    return ''.join(out)

def dedup_adjacent_while(text):
    out = []
    i = 0
    while i < len(text):
        out.append(text[i])
        j = i + 1
        while j < len(text) and text[j] == text[i]:
            j += 1
        i = j
    return ''.join(out)

def dedup_adjacent_comp(text):
    return ''.join(ch for i, ch in enumerate(text) if i == 0 or ch != text[i - 1])

def dedup_global_chars(text):
    return ''.join(dict.fromkeys(text))

def cancel_adjacent_pairs(text):
    stack = []
    for ch in text:
        if stack and stack[-1] == ch:
            stack.pop()
        else:
            stack.append(ch)
    return ''.join(stack)

def rotate_right_slice(values, k):
    if k < 0:
        raise ValueError('negative k')
    if not values:
        return []
    shift = k % len(values)
    if shift == 0:
        return list(values)
    return values[-shift:] + values[:-shift]

def rotate_right_modulo(values, k):
    if k < 0:
        raise ValueError('negative k')
    n = len(values)
    if n == 0:
        return []
    shift = k % n
    return [values[(i - shift) % n] for i in range(n)]

def rotate_right_reversals(values, k):
    if k < 0:
        raise ValueError('negative k')
    out = list(values)
    n = len(out)
    if n == 0:
        return out
    shift = k % n
    out.reverse()
    out[:shift] = reversed(out[:shift])
    out[shift:] = reversed(out[shift:])
    return out

def rotate_left_slice(values, k):
    if k < 0:
        raise ValueError('negative k')
    if not values:
        return []
    shift = k % len(values)
    return values[shift:] + values[:shift]

def rotate_right_inplace(values, k):
    if k < 0:
        raise ValueError('negative k')
    if not values:
        return values
    shift = k % len(values)
    for _ in range(shift):
        values.insert(0, values.pop())
    return values

def interleave_zip(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    out = []
    for a, b in zip(left, right):
        out.append(a)
        out.append(b)
    return out

def interleave_index(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    out = []
    for i in range(len(left)):
        out.extend([left[i], right[i]])
    return out

def interleave_comp(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return [item for pair in zip(left, right) for item in pair]

def interleave_while(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    out = []
    i = 0
    while i < len(left):
        out.append(left[i])
        out.append(right[i])
        i += 1
    return out

def interleave_right_first(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    out = []
    for a, b in zip(left, right):
        out.append(b)
        out.append(a)
    return out

def pair_lists_as_lists(left, right):
    if len(left) != len(right):
        raise ValueError('length mismatch')
    return [[a, b] for a, b in zip(left, right)]

def remove_all_comp(values, target):
    return [v for v in values if v != target]

def remove_all_for(values, target):
    out = []
    for v in values:
        if v != target:
            out.append(v)
    return out

def remove_all_filter(values, target):
    return list(filter(lambda v: v != target, values))

def remove_all_while(values, target):
    out = []
    i = 0
    while i < len(values):
        if values[i] != target:
            out.append(values[i])
        i += 1
    return out

def remove_first_only(values, target):
    out = list(values)
    if target in out:
        out.remove(target)
    return out

def remove_all_inplace(values, target):
    while target in values:
        values.remove(target)
    return values

def split_at_value_for(values, sep):
    groups = [[]]
    for item in values:
        if item == sep:
            groups.append([])
        else:
            groups[-1].append(item)
    return groups

def split_at_value_slice(values, sep):
    groups = []
    start = 0
    for idx, item in enumerate(values):
        if item == sep:
            groups.append(values[start:idx])
            start = idx + 1
    groups.append(values[start:])
    return groups

def split_at_value_while(values, sep):
    groups = []
    cur = []
    i = 0
    while i < len(values):
        if values[i] == sep:
            groups.append(cur)
            cur = []
        else:
            cur.append(values[i])
        i += 1
    groups.append(cur)
    return groups

def split_at_value_nonempty(values, sep):
    groups = []
    cur = []
    for item in values:
        if item == sep:
            if cur:
                groups.append(cur)
                cur = []
        else:
            cur.append(item)
    if cur:
        groups.append(cur)
    return groups

def split_at_first_sep(values, sep):
    for idx, item in enumerate(values):
        if item == sep:
            return [values[:idx], values[idx + 1:]]
    return [list(values)]

def invert_unique_for(mapping):
    out = {}
    for k, v in mapping.items():
        if v in out:
            raise ValueError('duplicate value')
        out[v] = k
    return out

def invert_unique_comp(mapping):
    if len(set(mapping.values())) != len(mapping):
        raise ValueError('duplicate value')
    return {v: k for k, v in mapping.items()}

def invert_unique_zip(mapping):
    vals = list(mapping.values())
    if len(set(vals)) != len(vals):
        raise ValueError('duplicate value')
    return dict(zip(vals, mapping.keys()))

def invert_overwrite(mapping):
    return {v: k for k, v in mapping.items()}

def invert_to_lists(mapping):
    out = {}
    for k, v in mapping.items():
        out.setdefault(v, []).append(k)
    return out

def sum_dicts_union_comp(left, right):
    return {k: left.get(k, 0) + right.get(k, 0) for k in set(left) | set(right)}

def sum_dicts_copy_add(left, right):
    out = dict(left)
    for k, v in right.items():
        out[k] = out.get(k, 0) + v
    return out

def sum_dicts_two_pass(left, right):
    out = {}
    for source in (left, right):
        for k, v in source.items():
            if k in out:
                out[k] += v
            else:
                out[k] = v
    return out

def sum_dicts_intersection(left, right):
    return {k: left[k] + right[k] for k in left if k in right}

def subtract_dicts_union(left, right):
    return {k: left.get(k, 0) - right.get(k, 0) for k in set(left) | set(right)}

def filter_dict_min_comp(mapping, threshold):
    return {k: v for k, v in mapping.items() if v >= threshold}

def filter_dict_min_for(mapping, threshold):
    out = {}
    for k, v in mapping.items():
        if v >= threshold:
            out[k] = v
    return out

def filter_dict_min_filter(mapping, threshold):
    return dict(filter(lambda item: item[1] >= threshold, mapping.items()))

def filter_dict_gt(mapping, threshold):
    return {k: v for k, v in mapping.items() if v > threshold}

def filter_dict_keys_only(mapping, threshold):
    return [k for k, v in mapping.items() if v >= threshold]

def group_by_first_setdefault(words):
    groups = {}
    for word in words:
        if not word:
            raise ValueError('empty string')
        groups.setdefault(word[0], []).append(word)
    return groups

def group_by_first_branch(words):
    groups = {}
    for word in words:
        if not word:
            raise ValueError('empty string')
        head = word[0]
        if head not in groups:
            groups[head] = []
        groups[head].append(word)
    return groups

def group_by_first_comp(words):
    if any(not w for w in words):
        raise ValueError('empty string')
    heads = dict.fromkeys(w[0] for w in words)
    return {h: [w for w in words if w[0] == h] for h in heads}

def count_by_first_char(words):
    counts = {}
    for word in words:
        if not word:
            raise ValueError('empty string')
        head = word[0]
        counts[head] = counts.get(head, 0) + 1
    return counts

def group_unique_by_first_char(words):
    groups = {}
    for word in words:
        if not word:
            raise ValueError('empty string')
        bucket = groups.setdefault(word[0], [])
        if word not in bucket:
            bucket.append(word)
    return groups

def sym_diff_xor(left, right):
    return sorted(set(left) ^ set(right))

def sym_diff_union_minus(left, right):
    a = set(left)
    b = set(right)
    return sorted((a | b) - (a & b))

def sym_diff_two_pass(left, right):
    s_left = set(left)
    s_right = set(right)
    result = set()
    for x in s_left:
        if x not in s_right:
            result.add(x)
    for x in s_right:
        if x not in s_left:
            result.add(x)
    return sorted(result)

def left_diff_sorted(left, right):
    return sorted(set(left) - set(right))

def intersection_sorted_ints(left, right):
    return sorted(set(left) & set(right))

def is_subset_method(subset, superset):
    return set(subset).issubset(set(superset))

def is_subset_all(subset, superset):
    allowed = set(superset)
    return all(x in allowed for x in subset)

def is_subset_for(subset, superset):
    allowed = set(superset)
    for x in subset:
        if x not in allowed:
            return False
    return True

def is_subset_diff(subset, superset):
    return len(set(subset) - set(superset)) == 0

def is_proper_subset_list(subset, superset):
    return set(subset) < set(superset)

def has_any_overlap_list(subset, superset):
    allowed = set(superset)
    return any(x in allowed for x in subset)

def diff_preserve_seen(left, right):
    blocked = set(right)
    seen = set()
    out = []
    for x in left:
        if x not in blocked and x not in seen:
            seen.add(x)
            out.append(x)
    return out

def diff_preserve_dict(left, right):
    blocked = set(right)
    return list(dict.fromkeys(x for x in left if x not in blocked))

def diff_preserve_linear(left, right):
    out = []
    for x in left:
        if x not in right and x not in out:
            out.append(x)
    return out

def diff_keep_duplicates(left, right):
    blocked = set(right)
    return [x for x in left if x not in blocked]

def diff_reversed_order(left, right):
    blocked = set(right)
    return list(reversed(list(dict.fromkeys(x for x in left if x not in blocked))))

def jaccard_set_ops(left, right):
    a = set(left)
    b = set(right)
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)

def jaccard_loop_count(left, right):
    a = set(left)
    b = set(right)
    if not a and not b:
        return 1.0
    inter = 0
    for x in a:
        if x in b:
            inter += 1
    union_size = len(a) + len(b) - inter
    return inter / union_size

def jaccard_dict_keys(left, right):
    a = dict.fromkeys(left)
    b = dict.fromkeys(right)
    if not a and not b:
        return 1.0
    inter = sum(1 for k in a if k in b)
    union = len({**a, **b})
    return inter / union

def dice_set_ops(left, right):
    a = set(left)
    b = set(right)
    if not a and not b:
        return 1.0
    return (2 * len(a & b)) / (len(a) + len(b))

def jaccard_empty_zero(left, right):
    a = set(left)
    b = set(right)
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)

def prefix_sums_for(values):
    out = []
    total = 0
    for v in values:
        total += v
        out.append(total)
    return out

def prefix_sums_while(values):
    out = []
    total = 0
    i = 0
    while i < len(values):
        total = total + values[i]
        out.append(total)
        i += 1
    return out

def prefix_sums_slices(values):
    return [sum(values[:i + 1]) for i in range(len(values))]

def exclusive_prefix_sums(values):
    out = []
    total = 0
    for v in values:
        out.append(total)
        total += v
    return out

def suffix_sums_for(values):
    out = [0] * len(values)
    total = 0
    for i in range(len(values) - 1, -1, -1):
        total += values[i]
        out[i] = total
    return out

def partition_even_odd_for(values):
    evens = []
    odds = []
    for v in values:
        if v % 2 == 0:
            evens.append(v)
        else:
            odds.append(v)
    return [evens, odds]

def partition_even_odd_comp(values):
    return [[v for v in values if v % 2 == 0], [v for v in values if v % 2 != 0]]

def partition_even_odd_while(values):
    buckets = [[], []]
    i = 0
    while i < len(values):
        buckets[values[i] % 2].append(values[i])
        i += 1
    return buckets

def partition_odd_even_comp(values):
    return [[v for v in values if v % 2 != 0], [v for v in values if v % 2 == 0]]

def partition_even_odd_sorted(values):
    evens = sorted(v for v in values if v % 2 == 0)
    odds = sorted(v for v in values if v % 2 != 0)
    return [evens, odds]

def max_subarray_kadane(values):
    if not values:
        raise ValueError('empty values')
    cur = values[0]
    best = values[0]
    for v in values[1:]:
        cur = max(v, cur + v)
        if cur > best:
            best = cur
    return best

def max_subarray_prefix(values):
    if not values:
        raise ValueError('empty values')
    prefix = 0
    min_prefix = 0
    best = values[0]
    for v in values:
        prefix += v
        cand = prefix - min_prefix
        if cand > best:
            best = cand
        if prefix < min_prefix:
            min_prefix = prefix
    return best

def max_subarray_bruteforce(values):
    if not values:
        raise ValueError('empty values')
    best = values[0]
    n = len(values)
    for i in range(n):
        total = 0
        for j in range(i, n):
            total += values[j]
            if total > best:
                best = total
    return best

def max_subarray_nonneg(values):
    if not values:
        raise ValueError('empty values')
    cur = 0
    best = 0
    for v in values:
        cur = max(0, cur + v)
        best = max(best, cur)
    return best

def max_subsequence_sum(values):
    if not values:
        raise ValueError('empty values')
    positives = [v for v in values if v > 0]
    return sum(positives) if positives else max(values)

def count_in_interval_sum(values, low, high):
    if low > high:
        raise ValueError('invalid bounds')
    return sum(1 for v in values if low <= v <= high)

def count_in_interval_for(values, low, high):
    if low > high:
        raise ValueError('invalid bounds')
    count = 0
    for v in values:
        if v >= low and v <= high:
            count += 1
    return count

def count_in_interval_comp(values, low, high):
    if low > high:
        raise ValueError('invalid bounds')
    return len([v for v in values if low <= v <= high])

def count_in_open_interval(values, low, high):
    if low > high:
        raise ValueError('invalid bounds')
    return sum(1 for v in values if low < v < high)

def sum_in_closed_interval(values, low, high):
    if low > high:
        raise ValueError('invalid bounds')
    return sum(v for v in values if low <= v <= high)

def pairwise_diff_zip(values):
    return [b - a for a, b in zip(values, values[1:])]

def pairwise_diff_for(values):
    out = []
    for i in range(1, len(values)):
        out.append(values[i] - values[i - 1])
    return out

def pairwise_diff_while(values):
    out = []
    i = 0
    while i + 1 < len(values):
        out.append(values[i + 1] - values[i])
        i += 1
    return out

def pairwise_abs_diff(values):
    return [abs(b - a) for a, b in zip(values, values[1:])]

def pairwise_diff_negated(values):
    return [a - b for a, b in zip(values, values[1:])]

def window_sums_sliding(values, window):
    if window <= 0:
        raise ValueError('window must be positive')
    if window > len(values):
        return []
    cur = sum(values[:window])
    out = [cur]
    for i in range(window, len(values)):
        cur += values[i] - values[i - window]
        out.append(cur)
    return out

def window_sums_slice(values, window):
    if window <= 0:
        raise ValueError('window must be positive')
    return [sum(values[i:i + window]) for i in range(len(values) - window + 1)]

def window_sums_prefix(values, window):
    if window <= 0:
        raise ValueError('window must be positive')
    if window > len(values):
        return []
    prefix = [0]
    for v in values:
        prefix.append(prefix[-1] + v)
    return [prefix[i + window] - prefix[i] for i in range(len(values) - window + 1)]

def chunk_sums_stride(values, window):
    if window <= 0:
        raise ValueError('window must be positive')
    return [sum(values[i:i + window]) for i in range(0, len(values) - window + 1, window)]

def window_averages_slice(values, window):
    if window <= 0:
        raise ValueError('window must be positive')
    return [sum(values[i:i + window]) / window for i in range(len(values) - window + 1)]

def dense_ranks_map(values):
    order = {val: idx + 1 for idx, val in enumerate(sorted(set(values)))}
    return [order[v] for v in values]

def dense_ranks_for(values):
    uniq = sorted(set(values))
    rank_of = {}
    r = 1
    for val in uniq:
        rank_of[val] = r
        r += 1
    out = []
    for v in values:
        out.append(rank_of[v])
    return out

def dense_ranks_count(values):
    uniq = set(values)
    return [1 + sum(1 for u in uniq if u < v) for v in values]

def dense_ranks_zero_based(values):
    order = {val: idx for idx, val in enumerate(sorted(set(values)))}
    return [order[v] for v in values]

def competition_ranks_for(values):
    ordered = sorted(values)
    return [ordered.index(v) + 1 for v in values]

def zip_sum_pad_range(left, right):
    limit = max(len(left), len(right))
    out = []
    for i in range(limit):
        a = left[i] if i < len(left) else 0
        b = right[i] if i < len(right) else 0
        out.append(a + b)
    return out

def zip_sum_pad_extend(left, right):
    n = max(len(left), len(right))
    p_left = left + [0] * (n - len(left))
    p_right = right + [0] * (n - len(right))
    return [a + b for a, b in zip(p_left, p_right)]

def zip_sum_pad_while(left, right):
    out = []
    i = 0
    while i < len(left) or i < len(right):
        val = 0
        if i < len(left):
            val += left[i]
        if i < len(right):
            val += right[i]
        out.append(val)
        i += 1
    return out

def zip_sum_shortest(left, right):
    return [a + b for a, b in zip(left, right)]

def zip_diff_pad(left, right):
    limit = max(len(left), len(right))
    return [(left[i] if i < len(left) else 0) - (right[i] if i < len(right) else 0) for i in range(limit)]

def cumulative_max_for(values):
    if not values:
        return []
    best = values[0]
    out = []
    for v in values:
        if v > best:
            best = v
        out.append(best)
    return out

def cumulative_max_slice(values):
    return [max(values[:i + 1]) for i in range(len(values))]

def cumulative_max_while(values):
    out = []
    if not values:
        return out
    cur = values[0]
    i = 0
    while i < len(values):
        cur = cur if cur >= values[i] else values[i]
        out.append(cur)
        i += 1
    return out

def cumulative_min_for(values):
    if not values:
        return []
    best = values[0]
    out = []
    for v in values:
        if v < best:
            best = v
        out.append(best)
    return out

def suffix_max_for(values):
    if not values:
        return []
    out = [0] * len(values)
    best = values[-1]
    for i in range(len(values) - 1, -1, -1):
        if values[i] > best:
            best = values[i]
        out[i] = best
    return out

def alt_sum_enum(values):
    total = 0
    for idx, v in enumerate(values):
        total += v if idx % 2 == 0 else -v
    return total

def alt_sum_slices(values):
    return sum(values[0::2]) - sum(values[1::2])

def alt_sum_sign_var(values):
    total = 0
    sign = 1
    for v in values:
        total += sign * v
        sign = -sign
    return total

def alt_sum_neg_start(values):
    return sum(values[1::2]) - sum(values[0::2])

def sum_even_indices_only(values):
    return sum(values[0::2])

def transpose_zip(matrix):
    if not matrix:
        return []
    width = len(matrix[0])
    if any(len(row) != width for row in matrix):
        raise ValueError('ragged matrix')
    if width == 0:
        return []
    return [list(col) for col in zip(*matrix)]

def transpose_comp(matrix):
    if not matrix:
        return []
    cols = len(matrix[0])
    if any(len(row) != cols for row in matrix):
        raise ValueError('ragged matrix')
    return [[matrix[r][c] for r in range(len(matrix))] for c in range(cols)]

def transpose_for(matrix):
    if not matrix:
        return []
    cols = len(matrix[0])
    for row in matrix:
        if len(row) != cols:
            raise ValueError('ragged matrix')
    out = []
    for c in range(cols):
        col = []
        for r in range(len(matrix)):
            col.append(matrix[r][c])
        out.append(col)
    return out

def reverse_matrix_rows(matrix):
    if not matrix:
        return []
    cols = len(matrix[0])
    if any(len(row) != cols for row in matrix):
        raise ValueError('ragged matrix')
    return [list(row) for row in reversed(matrix)]

def rotate_90_clockwise(matrix):
    if not matrix:
        return []
    cols = len(matrix[0])
    if any(len(row) != cols for row in matrix):
        raise ValueError('ragged matrix')
    if cols == 0:
        return []
    return [list(col) for col in zip(*reversed(matrix))]

def diag_sum_gen(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ValueError('not square')
    return sum(matrix[i][i] for i in range(n))

def diag_sum_for(matrix):
    n = len(matrix)
    total = 0
    for i, row in enumerate(matrix):
        if len(row) != n:
            raise ValueError('not square')
        total += row[i]
    return total

def diag_sum_while(matrix):
    n = len(matrix)
    for row in matrix:
        if len(row) != n:
            raise ValueError('not square')
    total = 0
    i = 0
    while i < n:
        total += matrix[i][i]
        i += 1
    return total

def anti_diag_sum(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ValueError('not square')
    return sum(matrix[i][n - 1 - i] for i in range(n))

def matrix_total_sum(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        raise ValueError('not square')
    return sum(val for row in matrix for val in row)

def row_sums_comp(matrix):
    return [sum(row) for row in matrix]

def row_sums_for(matrix):
    out = []
    for row in matrix:
        total = 0
        for v in row:
            total += v
        out.append(total)
    return out

def row_sums_map(matrix):
    return list(map(sum, matrix))

def col_sums_zip(matrix):
    if not matrix:
        return []
    return [sum(col) for col in zip(*matrix)]

def row_maxes_comp(matrix):
    return [max(row) if row else 0 for row in matrix]

def is_symmetric_triangle(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        return False
    for i in range(n):
        for j in range(i + 1, n):
            if matrix[i][j] != matrix[j][i]:
                return False
    return True

def is_symmetric_transpose(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        return False
    if n == 0:
        return True
    return [list(col) for col in zip(*matrix)] == matrix

def is_symmetric_all(matrix):
    n = len(matrix)
    if not all(len(row) == n for row in matrix):
        return False
    return all(matrix[i][j] == matrix[j][i] for i in range(n) for j in range(n))

def is_row_palindrome_matrix(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        return False
    return all(row == row[::-1] for row in matrix)

def is_constant_diagonal(matrix):
    n = len(matrix)
    if any(len(row) != n for row in matrix):
        return False
    if n == 0:
        return True
    first = matrix[0][0]
    return all(matrix[i][i] == first for i in range(n))

def scalar_mul_comp(matrix, factor):
    return [[val * factor for val in row] for row in matrix]

def scalar_mul_for(matrix, factor):
    out = []
    for row in matrix:
        new_row = []
        for val in row:
            new_row.append(val * factor)
        out.append(new_row)
    return out

def scalar_mul_map(matrix, factor):
    return [list(map(lambda v: v * factor, row)) for row in matrix]

def scalar_add_comp(matrix, factor):
    return [[val + factor for val in row] for row in matrix]

def scalar_mul_inplace(matrix, factor):
    for r in range(len(matrix)):
        for c in range(len(matrix[r])):
            matrix[r][c] *= factor
    return matrix

def is_identity_for(matrix):
    n = len(matrix)
    for i, row in enumerate(matrix):
        if len(row) != n:
            return False
        for j, val in enumerate(row):
            expected = 1 if i == j else 0
            if val != expected:
                return False
    return True

def is_identity_all(matrix):
    n = len(matrix)
    return all(len(row) == n for row in matrix) and all(
        matrix[i][j] == (1 if i == j else 0) for i in range(n) for j in range(n)
    )

def is_identity_build(matrix):
    n = len(matrix)
    expected = [[1 if i == j else 0 for j in range(n)] for i in range(n)]
    return matrix == expected

def has_unit_diagonal_only(matrix):
    n = len(matrix)
    return all(len(row) == n for row in matrix) and all(matrix[i][i] == 1 for i in range(n))

def is_anti_identity(matrix):
    n = len(matrix)
    return all(len(row) == n for row in matrix) and all(
        matrix[i][j] == (1 if i + j == n - 1 else 0) for i in range(n) for j in range(n)
    )

def hex_digit_builtin(ch):
    if len(ch) != 1 or ch not in '0123456789abcdefABCDEF':
        raise ValueError('invalid hex digit')
    return int(ch, 16)

def hex_digit_ord(ch):
    if len(ch) != 1:
        raise ValueError('invalid hex digit')
    code = ord(ch)
    if 48 <= code <= 57:
        return code - 48
    if 97 <= code <= 102:
        return code - 87
    if 65 <= code <= 70:
        return code - 55
    raise ValueError('invalid hex digit')

def hex_digit_index(ch):
    if len(ch) != 1:
        raise ValueError('invalid hex digit')
    pos = '0123456789abcdef'.find(ch.lower())
    if pos < 0:
        raise ValueError('invalid hex digit')
    return pos

def hex_digit_table(ch):
    table = {'0': 0, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, 'a': 10, 'b': 11, 'c': 12, 'd': 13, 'e': 14, 'f': 15}
    key = ch.lower()
    if len(ch) != 1 or key not in table:
        raise ValueError('invalid hex digit')
    return table[key]

def hex_digit_lower_only(ch):
    pos = '0123456789abcdef'.find(ch)
    if len(ch) != 1 or pos < 0:
        raise ValueError('invalid hex digit')
    return pos

def hex_digit_letter_offset_bug(ch):
    if len(ch) != 1:
        raise ValueError('invalid hex digit')
    code = ord(ch.lower())
    if 48 <= code <= 57:
        return code - 48
    if 97 <= code <= 102:
        return code - 86
    raise ValueError('invalid hex digit')

def ascii_digit_ord(ch):
    if len(ch) != 1 or not ('0' <= ch <= '9'):
        raise ValueError('not an ascii digit')
    return ord(ch) - ord('0')

def ascii_digit_find(ch):
    if len(ch) != 1:
        raise ValueError('not an ascii digit')
    idx = '0123456789'.find(ch)
    if idx < 0:
        raise ValueError('not an ascii digit')
    return idx

def ascii_digit_builtin(ch):
    if len(ch) != 1 or ch not in '0123456789':
        raise ValueError('not an ascii digit')
    return int(ch)

def ascii_digit_raw_ord(ch):
    if len(ch) != 1 or not ('0' <= ch <= '9'):
        raise ValueError('not an ascii digit')
    return ord(ch)

def ascii_digit_nine_complement(ch):
    if len(ch) != 1 or not ('0' <= ch <= '9'):
        raise ValueError('not an ascii digit')
    return 9 - (ord(ch) - ord('0'))

def roman_symbol_dict(sym):
    values = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}
    if sym not in values:
        raise ValueError('invalid roman symbol')
    return values[sym]

def roman_symbol_branch(sym):
    if sym == 'I':
        return 1
    if sym == 'V':
        return 5
    if sym == 'X':
        return 10
    if sym == 'L':
        return 50
    if sym == 'C':
        return 100
    if sym == 'D':
        return 500
    if sym == 'M':
        return 1000
    raise ValueError('invalid roman symbol')

def roman_symbol_tuples(sym):
    syms = ('I', 'V', 'X', 'L', 'C', 'D', 'M')
    vals = (1, 5, 10, 50, 100, 500, 1000)
    for s, v in zip(syms, vals):
        if s == sym:
            return v
    raise ValueError('invalid roman symbol')

def roman_symbol_wrong_d(sym):
    values = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 100, 'M': 1000}
    if sym not in values:
        raise ValueError('invalid roman symbol')
    return values[sym]

def roman_symbol_ordinal(sym):
    pos = 'IVXLCDM'.find(sym)
    if len(sym) != 1 or pos < 0:
        raise ValueError('invalid roman symbol')
    return pos + 1

def is_valid_ipv4_loop(text):
    parts = text.split('.')
    if len(parts) != 4:
        return False
    for part in parts:
        if not part or not all('0' <= ch <= '9' for ch in part):
            return False
        if len(part) > 1 and part[0] == '0':
            return False
        if int(part) > 255:
            return False
    return True

def is_valid_ipv4_roundtrip(text):
    parts = text.split('.')
    if len(parts) != 4:
        return False
    for part in parts:
        if not part or not all('0' <= ch <= '9' for ch in part):
            return False
        num = int(part)
        if num < 0 or num > 255 or str(num) != part:
            return False
    return True

def is_valid_ipv4_all(text):
    parts = text.split('.')
    return len(parts) == 4 and all(
        bool(p) and all('0' <= c <= '9' for c in p) and (len(p) == 1 or p[0] != '0') and 0 <= int(p) <= 255
        for p in parts
    )

def is_valid_ipv4_leading_zero(text):
    parts = text.split('.')
    if len(parts) != 4:
        return False
    for part in parts:
        if not part or not all('0' <= ch <= '9' for ch in part):
            return False
        if int(part) > 255:
            return False
    return True

def is_valid_ipv4_lt_255(text):
    parts = text.split('.')
    if len(parts) != 4:
        return False
    for part in parts:
        if not part or not all('0' <= ch <= '9' for ch in part):
            return False
        if len(part) > 1 and part[0] == '0':
            return False
        if int(part) >= 255:
            return False
    return True

def is_reachable_bfs(graph, start, target):
    if start == target:
        return True
    visited = {start}
    queue = [start]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        for nxt in graph.get(node, []):
            if nxt == target:
                return True
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return False

def is_reachable_dfs_stack(graph, start, target):
    visited = set()
    stack = [start]
    while stack:
        node = stack.pop()
        if node == target:
            return True
        if node in visited:
            continue
        visited.add(node)
        for nxt in graph.get(node, []):
            if nxt not in visited:
                stack.append(nxt)
    return False

def is_reachable_dfs_rec(graph, start, target):
    visited = set()
    def visit(node):
        if node == target:
            return True
        visited.add(node)
        for nxt in graph.get(node, []):
            if nxt not in visited and visit(nxt):
                return True
        return False
    return visit(start)

def is_reachable_frontier(graph, start, target):
    seen = {start}
    frontier = {start}
    while frontier:
        if target in frontier:
            return True
        nxt_frontier = set()
        for node in frontier:
            for nb in graph.get(node, []):
                if nb not in seen:
                    seen.add(nb)
                    nxt_frontier.add(nb)
        frontier = nxt_frontier
    return False

def is_direct_edge(graph, start, target):
    return start == target or target in graph.get(start, [])

def is_reachable_undirected(graph, start, target):
    undir = {}
    for u, nbs in graph.items():
        undir.setdefault(u, set())
        for v in nbs:
            undir[u].add(v)
            undir.setdefault(v, set()).add(u)
    seen = {start}
    stack = [start]
    while stack:
        node = stack.pop()
        if node == target:
            return True
        for nb in undir.get(node, ()):
            if nb not in seen:
                seen.add(nb)
                stack.append(nb)
    return False

def out_degree_comp(graph):
    return {node: len(nbs) for node, nbs in graph.items()}

def out_degree_for(graph):
    deg = {}
    for node in graph:
        count = 0
        for _ in graph[node]:
            count += 1
        deg[node] = count
    return deg

def out_degree_zip(graph):
    keys = list(graph.keys())
    counts = list(map(len, graph.values()))
    return dict(zip(keys, counts))

def out_degree_unique_neighbors(graph):
    return {node: len(set(nbs)) for node, nbs in graph.items()}

def graph_total_edges(graph):
    return sum(len(nbs) for nbs in graph.values())

def in_degree_accumulate(graph):
    deg = {node: 0 for node in graph}
    for nbs in graph.values():
        for target in nbs:
            deg[target] = deg.get(target, 0) + 1
    return deg

def in_degree_comp(graph):
    return {node: sum(nbs.count(node) for nbs in graph.values()) for node in graph}

def in_degree_nested_for(graph):
    deg = {}
    for node in graph:
        deg[node] = 0
    for u in graph:
        for v in graph[u]:
            if v in deg:
                deg[v] += 1
            else:
                deg[v] = 1
    return deg

def in_degree_nonzero_only(graph):
    deg = {}
    for nbs in graph.values():
        for v in nbs:
            deg[v] = deg.get(v, 0) + 1
    return deg

def total_degree_map(graph):
    deg = {node: len(nbs) for node, nbs in graph.items()}
    for nbs in graph.values():
        for v in nbs:
            deg[v] = deg.get(v, 0) + 1
    return deg

def shortest_path_bfs_queue(graph, start, target):
    if start == target:
        return 0
    dist = {start: 0}
    queue = [start]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        for nb in graph.get(node, []):
            if nb == target:
                return dist[node] + 1
            if nb not in dist:
                dist[nb] = dist[node] + 1
                queue.append(nb)
    return -1

def shortest_path_frontier(graph, start, target):
    visited = {start}
    frontier = [start]
    steps = 0
    while frontier:
        if target in frontier:
            return steps
        nxt = []
        for node in frontier:
            for nb in graph.get(node, []):
                if nb not in visited:
                    visited.add(nb)
                    nxt.append(nb)
        frontier = nxt
        steps += 1
    return -1

def shortest_path_relax(graph, start, target):
    if start == target:
        return 0
    nodes = set(graph.keys()) | {start, target}
    for nbs in graph.values():
        nodes.update(nbs)
    dist = {start: 0}
    for _ in range(len(nodes) - 1):
        changed = False
        for u, nbs in graph.items():
            if u in dist:
                for v in nbs:
                    cand = dist[u] + 1
                    if v not in dist or cand < dist[v]:
                        dist[v] = cand
                        changed = True
        if not changed:
            break
    return dist.get(target, -1)

def dfs_any_path_length(graph, start, target):
    visited = set()
    stack = [(start, 0)]
    while stack:
        node, depth = stack.pop()
        if node == target:
            return depth
        if node in visited:
            continue
        visited.add(node)
        for nb in reversed(graph.get(node, [])):
            if nb not in visited:
                stack.append((nb, depth + 1))
    return -1

def shortest_path_vertex_count(graph, start, target):
    if start == target:
        return 1
    dist = {start: 1}
    queue = [start]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        for nb in graph.get(node, []):
            if nb == target:
                return dist[node] + 1
            if nb not in dist:
                dist[nb] = dist[node] + 1
                queue.append(nb)
    return -1

def has_cycle_kahn(graph):
    nodes = set(graph.keys())
    for nbs in graph.values():
        nodes.update(nbs)
    indeg = {u: 0 for u in nodes}
    for u, nbs in graph.items():
        for v in nbs:
            indeg[v] += 1
    queue = [u for u, d in indeg.items() if d == 0]
    visited = 0
    head = 0
    while head < len(queue):
        u = queue[head]
        head += 1
        visited += 1
        for v in graph.get(u, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    return visited < len(nodes)

def has_cycle_dfs_colors(graph):
    state = {}
    def dfs(u):
        state[u] = 1
        for v in graph.get(u, []):
            s = state.get(v, 0)
            if s == 1:
                return True
            if s == 0 and dfs(v):
                return True
        state[u] = 2
        return False
    for node in graph:
        if state.get(node, 0) == 0 and dfs(node):
            return True
    return False

def has_cycle_sink_prune(graph):
    nodes = set(graph.keys())
    for nbs in graph.values():
        nodes.update(nbs)
    remaining = {u: set(graph.get(u, [])) for u in nodes}
    while True:
        sinks = [u for u, nbs in remaining.items() if not nbs]
        if not sinks:
            break
        sink_set = set(sinks)
        for u in sinks:
            del remaining[u]
        for u in remaining:
            remaining[u] -= sink_set
    return len(remaining) > 0

def has_self_loop(graph):
    return any(u in nbs for u, nbs in graph.items())

def has_revisited_node_bug(graph):
    visited = set()
    def dfs(u):
        visited.add(u)
        for v in graph.get(u, []):
            if v in visited or dfs(v):
                return True
        return False
    for u in graph:
        if u not in visited and dfs(u):
            return True
    return False

def gcd_euclid_while(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    x, y = a, b
    while y != 0:
        x, y = y, x % y
    return x

def gcd_euclid_rec(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    def helper(x, y):
        return x if y == 0 else helper(y, x % y)
    return helper(a, b)

def gcd_subtraction(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    x, y = a, b
    while x != y:
        if x > y:
            x -= y
        else:
            y -= x
    return x

def gcd_divisor_scan(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    for d in range(min(a, b), 0, -1):
        if a % d == 0 and b % d == 0:
            return d
    return 1

def smallest_common_factor(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    for d in range(2, min(a, b) + 1):
        if a % d == 0 and b % d == 0:
            return d
    return 1

def min_positive_pair(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    return min(a, b)

def lcm_via_gcd(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    x, y = a, b
    while y != 0:
        x, y = y, x % y
    return (a // x) * b

def lcm_step_while(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    step = max(a, b)
    other = min(a, b)
    cand = step
    while cand % other != 0:
        cand += step
    return cand

def lcm_range_scan(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    hi = max(a, b)
    for cand in range(hi, a * b + 1, hi):
        if cand % a == 0 and cand % b == 0:
            return cand
    return a * b

def product_positive_pair(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    return a * b

def max_positive_pair(a, b):
    if a <= 0 or b <= 0:
        raise ValueError('inputs must be positive')
    return max(a, b)

def ncr_multiplicative(n, k):
    if n < 0 or k < 0:
        raise ValueError('negative argument')
    if k > n:
        return 0
    r = min(k, n - k)
    res = 1
    for i in range(1, r + 1):
        res = res * (n - r + i) // i
    return res

def ncr_pascal_dp(n, k):
    if n < 0 or k < 0:
        raise ValueError('negative argument')
    if k > n:
        return 0
    row = [1]
    for _ in range(n):
        row = [1] + [row[i] + row[i + 1] for i in range(len(row) - 1)] + [1]
    return row[k]

def ncr_factorial(n, k):
    if n < 0 or k < 0:
        raise ValueError('negative argument')
    if k > n:
        return 0
    def fact(m):
        p = 1
        for i in range(2, m + 1):
            p *= i
        return p
    return fact(n) // (fact(k) * fact(n - k))

def npr_loop(n, k):
    if n < 0 or k < 0:
        raise ValueError('negative argument')
    if k > n:
        return 0
    res = 1
    for i in range(k):
        res *= (n - i)
    return res

def ncr_strict_bounds(n, k):
    if n < 0 or k < 0 or k > n:
        raise ValueError('out of bounds')
    r = min(k, n - k)
    res = 1
    for i in range(1, r + 1):
        res = res * (n - r + i) // i
    return res

def catalan_dp(n):
    if n < 0 or n > 10:
        raise ValueError('n out of 0..10')
    dp = [0] * (n + 1)
    dp[0] = 1
    for i in range(1, n + 1):
        total = 0
        for j in range(i):
            total += dp[j] * dp[i - 1 - j]
        dp[i] = total
    return dp[n]

def catalan_recurrence(n):
    if n < 0 or n > 10:
        raise ValueError('n out of 0..10')
    c = 1
    for i in range(n):
        c = c * 2 * (2 * i + 1) // (i + 2)
    return c

def catalan_binomial(n):
    if n < 0 or n > 10:
        raise ValueError('n out of 0..10')
    res = 1
    for i in range(1, n + 1):
        res = res * (2 * n - n + i) // i
    return res // (n + 1)

def central_binomial_0_10(n):
    if n < 0 or n > 10:
        raise ValueError('n out of 0..10')
    res = 1
    for i in range(1, n + 1):
        res = res * (n + i) // i
    return res

def catalan_shifted_plus_one(n):
    if n < 0 or n > 10:
        raise ValueError('n out of 0..10')
    c = 1
    for i in range(n + 1):
        c = c * 2 * (2 * i + 1) // (i + 2)
    return c

def days_in_month_tuple(month, is_leap):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    base = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if month == 2 and is_leap:
        return 29
    return base[month - 1]

def days_in_month_sets(month, is_leap):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    if month == 2:
        return 29 if is_leap else 28
    if month in {4, 6, 9, 11}:
        return 30
    return 31

def days_in_month_formula(month, is_leap):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    if month == 2:
        return 28 + (1 if is_leap else 0)
    return 30 + ((month + (month // 8)) % 2)

def days_in_month_ignore_leap(month, is_leap):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    return (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1]

def days_in_month_alt_bug(month, is_leap):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    if month == 2:
        return 29 if is_leap else 28
    return 31 if month % 2 == 1 else 30

def month_to_quarter_div(month):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    return (month - 1) // 3 + 1

def month_to_quarter_branch(month):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    if month <= 3:
        return 1
    if month <= 6:
        return 2
    if month <= 9:
        return 3
    return 4

def month_to_quarter_table(month):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    return (1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4)[month - 1]

def month_to_quarter_bug(month):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    return month // 3 + 1

def month_to_half(month):
    if month < 1 or month > 12:
        raise ValueError('invalid month')
    return 1 if month <= 6 else 2

def is_weekend_ge(day):
    if day < 0 or day > 6:
        raise ValueError('invalid weekday')
    return day >= 5

def is_weekend_set(day):
    if day < 0 or day > 6:
        raise ValueError('invalid weekday')
    return day in {5, 6}

def is_weekend_table(day):
    if day < 0 or day > 6:
        raise ValueError('invalid weekday')
    return (False, False, False, False, False, True, True)[day]

def is_workday_lt(day):
    if day < 0 or day > 6:
        raise ValueError('invalid weekday')
    return day < 5

def is_weekend_sun_zero(day):
    if day < 0 or day > 6:
        raise ValueError('invalid weekday')
    return day in {0, 6}

def hms_to_sec_formula(hours, minutes, seconds):
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        raise ValueError('invalid time')
    return hours * 3600 + minutes * 60 + seconds

def hms_to_sec_horner(hours, minutes, seconds):
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        raise ValueError('invalid time')
    total = hours
    total = total * 60 + minutes
    total = total * 60 + seconds
    return total

def hms_to_sec_weights(hours, minutes, seconds):
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        raise ValueError('invalid time')
    return sum(v * w for v, w in zip((hours, minutes, seconds), (3600, 60, 1)))

def hms_to_total_minutes(hours, minutes, seconds):
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        raise ValueError('invalid time')
    return hours * 60 + minutes

def hms_wrong_factor(hours, minutes, seconds):
    if hours < 0 or not (0 <= minutes < 60) or not (0 <= seconds < 60):
        raise ValueError('invalid time')
    return hours * 600 + minutes * 60 + seconds

def drop_none_comp(values):
    return [v for v in values if v is not None]

def drop_none_for(values):
    out = []
    for v in values:
        if v is not None:
            out.append(v)
    return out

def drop_none_filter(values):
    return list(filter(lambda v: v is not None, values))

def drop_falsy_comp(values):
    return [v for v in values if v]

def count_none_values(values):
    return sum(1 for v in values if v is None)

def fill_none_comp(values, default):
    return [default if v is None else v for v in values]

def fill_none_for(values, default):
    out = []
    for v in values:
        if v is None:
            out.append(default)
        else:
            out.append(v)
    return out

def fill_none_map(values, default):
    return list(map(lambda v: default if v is None else v, values))

def fill_falsy_or(values, default):
    return [v or default for v in values]

def fill_none_inplace(values, default):
    for i in range(len(values)):
        if values[i] is None:
            values[i] = default
    return values

def clip_values_minmax(values, low, high):
    if low > high:
        raise ValueError('low > high')
    return [max(low, min(high, v)) for v in values]

def clip_values_for(values, low, high):
    if low > high:
        raise ValueError('low > high')
    out = []
    for v in values:
        if v < low:
            out.append(low)
        elif v > high:
            out.append(high)
        else:
            out.append(v)
    return out

def clip_values_sort3(values, low, high):
    if low > high:
        raise ValueError('low > high')
    return [sorted((low, v, high))[1] for v in values]

def filter_in_bounds(values, low, high):
    if low > high:
        raise ValueError('low > high')
    return [v for v in values if low <= v <= high]

def clip_upper_only(values, low, high):
    if low > high:
        raise ValueError('low > high')
    return [min(high, v) for v in values]

def clean_strings_for(items):
    out = []
    for s in items:
        trimmed = s.strip()
        if trimmed:
            out.append(trimmed)
    return out

def clean_strings_comp(items):
    return [s for s in (item.strip() for item in items) if s]

def clean_strings_map_filter(items):
    return list(filter(None, map(str.strip, items)))

def strip_keep_empty(items):
    return [s.strip() for s in items]

def drop_blank_untrimmed(items):
    return [s for s in items if s.strip()]

def dedup_records_seen(records, field_name):
    seen = set()
    out = []
    for rec in records:
        key = rec[field_name]
        if key not in seen:
            seen.add(key)
            out.append(rec)
    return out

def dedup_records_dict(records, field_name):
    table = {}
    for rec in records:
        key = rec[field_name]
        if key not in table:
            table[key] = rec
    return list(table.values())

def dedup_records_while(records, field_name):
    seen = set()
    out = []
    i = 0
    while i < len(records):
        rec = records[i]
        k = rec[field_name]
        if k not in seen:
            seen.add(k)
            out.append(rec)
        i += 1
    return out

def dedup_records_last(records, field_name):
    table = {rec[field_name]: rec for rec in records}
    return list(table.values())

def unique_field_values(records, field_name):
    return list(dict.fromkeys(rec[field_name] for rec in records))

def snake_to_camel_split(text):
    if not text:
        return ''
    parts = text.split('_')
    return parts[0] + ''.join(p[:1].upper() + p[1:] for p in parts[1:])

def snake_to_camel_scan(text):
    out = []
    upper_next = False
    for ch in text:
        if ch == '_':
            upper_next = True
        elif upper_next:
            out.append(ch.upper())
            upper_next = False
        else:
            out.append(ch)
    return ''.join(out)

def snake_to_camel_enum(text):
    if not text:
        return ''
    words = text.split('_')
    res = []
    for i, w in enumerate(words):
        res.append(w if i == 0 else w.capitalize())
    return ''.join(res)

def snake_to_pascal(text):
    return ''.join(p.capitalize() for p in text.split('_') if p)

def strip_underscores_only(text):
    return text.replace('_', '')

def camel_to_snake_for(text):
    out = []
    for ch in text:
        if 'A' <= ch <= 'Z':
            out.append('_')
            out.append(ch.lower())
        else:
            out.append(ch)
    return ''.join(out)

def camel_to_snake_gen(text):
    return ''.join('_' + ch.lower() if ch.isupper() else ch for ch in text)

def camel_to_snake_while(text):
    parts = []
    i = 0
    while i < len(text):
        c = text[i]
        if c.isupper():
            parts.append('_' + c.lower())
        else:
            parts.append(c)
        i += 1
    return ''.join(parts)

def camel_to_kebab(text):
    return ''.join('-' + ch.lower() if ch.isupper() else ch for ch in text)

def camel_to_lower_only(text):
    return text.lower()

def slugify_scan(text):
    out = []
    in_sep = False
    for ch in text.lower():
        if ('a' <= ch <= 'z') or ('0' <= ch <= '9'):
            if in_sep and out:
                out.append('-')
            out.append(ch)
            in_sep = False
        else:
            in_sep = True
    return ''.join(out)

def slugify_split(text):
    cleaned = ''.join(ch if (('a' <= ch <= 'z') or ('0' <= ch <= '9')) else ' ' for ch in text.lower())
    return '-'.join(cleaned.split())

def slugify_tokens(text):
    tokens = []
    cur = []
    for ch in text.lower():
        if ('a' <= ch <= 'z') or ('0' <= ch <= '9'):
            cur.append(ch)
        elif cur:
            tokens.append(''.join(cur))
            cur = []
    if cur:
        tokens.append(''.join(cur))
    return '-'.join(tokens)

def slugify_spaces_only(text):
    return '-'.join(text.lower().split())

def slugify_underscore(text):
    cleaned = ''.join(ch if (('a' <= ch <= 'z') or ('0' <= ch <= '9')) else ' ' for ch in text.lower())
    return '_'.join(cleaned.split())

def strip_punct_gen(text):
    punct = set('.,!?;:-')
    return ''.join(ch for ch in text if ch not in punct)

def strip_punct_for(text):
    out = []
    for ch in text:
        if ch not in '.,!?;:-':
            out.append(ch)
    return ''.join(out)

def strip_punct_replace(text):
    res = text
    for ch in '.,!?;:-':
        res = res.replace(ch, '')
    return res

def strip_edge_punct(text):
    return text.strip('.,!?;:-')

def punct_to_space(text):
    return ''.join(' ' if ch in '.,!?;:-' else ch for ch in text)

def title_words_split(text):
    return ' '.join(word.capitalize() for word in text.split())

def title_words_for(text):
    out = []
    for word in text.split():
        out.append(word[0].upper() + word[1:].lower())
    return ' '.join(out)

def title_words_scan(text):
    out = []
    in_word = False
    for ch in text:
        if ch.isspace():
            in_word = False
        else:
            if not in_word:
                if out:
                    out.append(' ')
                out.append(ch.upper())
                in_word = True
            else:
                out.append(ch.lower())
    return ''.join(out)

def upper_words_split(text):
    return ' '.join(word.upper() for word in text.split())

def sentence_case_split(text):
    joined = ' '.join(text.split())
    return joined.capitalize()

def pad_left_rjust(text, width, fill_char):
    if width < 0 or len(fill_char) != 1:
        raise ValueError('invalid padding parameters')
    return text.rjust(width, fill_char)

def pad_left_concat(text, width, fill_char):
    if width < 0 or len(fill_char) != 1:
        raise ValueError('invalid padding parameters')
    missing = width - len(text)
    if missing <= 0:
        return text
    return (fill_char * missing) + text

def pad_left_while(text, width, fill_char):
    if width < 0 or len(fill_char) != 1:
        raise ValueError('invalid padding parameters')
    chars = []
    needed = width - len(text)
    while needed > 0:
        chars.append(fill_char)
        needed -= 1
    return ''.join(chars) + text

def pad_right_ljust(text, width, fill_char):
    if width < 0 or len(fill_char) != 1:
        raise ValueError('invalid padding parameters')
    return text.ljust(width, fill_char)

def pad_left_or_truncate(text, width, fill_char):
    if width < 0 or len(fill_char) != 1:
        raise ValueError('invalid padding parameters')
    if len(text) >= width:
        return text[:width]
    return (fill_char * (width - len(text))) + text

def median_sorted_index(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0

def median_symmetric(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    n = len(ordered)
    return (ordered[(n - 1) // 2] + ordered[n // 2]) / 2.0

def median_insertion(values):
    if not values:
        raise ValueError('empty values')
    arr = []
    for v in values:
        pos = 0
        while pos < len(arr) and arr[pos] <= v:
            pos += 1
        arr.insert(pos, v)
    n = len(arr)
    return (arr[(n - 1) // 2] + arr[n // 2]) / 2.0

def lower_median_float(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    return float(ordered[(len(ordered) - 1) // 2])

def upper_median_float(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    return float(ordered[len(ordered) // 2])

def pop_variance_two_pass(values):
    if not values:
        raise ValueError('empty values')
    mean = sum(values) / len(values)
    return sum((v - mean) ** 2 for v in values) / len(values)

def pop_variance_for(values):
    if not values:
        raise ValueError('empty values')
    n = len(values)
    mean = sum(values) / n
    acc = 0.0
    for v in values:
        diff = v - mean
        acc += diff * diff
    return acc / n

def pop_variance_moments(values):
    if not values:
        raise ValueError('empty values')
    n = len(values)
    mean = sum(values) / n
    mean_sq = sum(v * v for v in values) / n
    return mean_sq - mean * mean

def sample_variance(values):
    if len(values) < 2:
        raise ValueError('need at least two values')
    mean = sum(values) / len(values)
    return sum((v - mean) ** 2 for v in values) / (len(values) - 1)

def mean_abs_deviation(values):
    if not values:
        raise ValueError('empty values')
    mean = sum(values) / len(values)
    return sum(abs(v - mean) for v in values) / len(values)

def range_span_builtin(values):
    if not values:
        raise ValueError('empty values')
    return max(values) - min(values)

def range_span_single_pass(values):
    if not values:
        raise ValueError('empty values')
    lo = values[0]
    hi = values[0]
    for v in values[1:]:
        if v < lo:
            lo = v
        if v > hi:
            hi = v
    return hi - lo

def range_span_sorted(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    return ordered[-1] - ordered[0]

def endpoint_diff_abs(values):
    if not values:
        raise ValueError('empty values')
    return abs(values[-1] - values[0])

def range_span_inclusive(values):
    if not values:
        raise ValueError('empty values')
    return max(values) - min(values) + 1

def weighted_avg_zip(values, weights):
    if not values or len(values) != len(weights) or any(w < 0 for w in weights):
        raise ValueError('invalid inputs')
    total_w = sum(weights)
    if total_w <= 0:
        raise ValueError('zero total weight')
    return sum(v * w for v, w in zip(values, weights)) / total_w

def weighted_avg_for(values, weights):
    if not values or len(values) != len(weights):
        raise ValueError('invalid inputs')
    num = 0
    den = 0
    for i in range(len(values)):
        if weights[i] < 0:
            raise ValueError('negative weight')
        num += values[i] * weights[i]
        den += weights[i]
    if den <= 0:
        raise ValueError('zero total weight')
    return num / den

def weighted_avg_while(values, weights):
    if not values or len(values) != len(weights):
        raise ValueError('invalid inputs')
    num = 0
    den = 0
    i = 0
    while i < len(values):
        w = weights[i]
        if w < 0:
            raise ValueError('negative weight')
        num += values[i] * w
        den += w
        i += 1
    if den == 0:
        raise ValueError('zero total weight')
    return num / den

def unweighted_avg_ignoring_weights(values, weights):
    if not values or len(values) != len(weights) or any(w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError('invalid inputs')
    return sum(values) / len(values)

def weighted_sum_div_count(values, weights):
    if not values or len(values) != len(weights) or any(w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError('invalid inputs')
    return sum(v * w for v, w in zip(values, weights)) / len(values)

def mode_smallest_dict(values):
    if not values:
        raise ValueError('empty values')
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return min(counts.keys(), key=lambda k: (-counts[k], k))

def mode_smallest_sorted_runs(values):
    if not values:
        raise ValueError('empty values')
    ordered = sorted(values)
    best_val = ordered[0]
    best_cnt = 1
    cur_val = ordered[0]
    cur_cnt = 1
    for v in ordered[1:]:
        if v == cur_val:
            cur_cnt += 1
        else:
            if cur_cnt > best_cnt:
                best_cnt = cur_cnt
                best_val = cur_val
            cur_val = v
            cur_cnt = 1
    if cur_cnt > best_cnt:
        best_val = cur_val
    return best_val

def mode_smallest_set(values):
    if not values:
        raise ValueError('empty values')
    best_val = None
    best_cnt = -1
    for v in sorted(set(values)):
        cnt = values.count(v)
        if cnt > best_cnt:
            best_cnt = cnt
            best_val = v
    return best_val

def mode_largest_tie(values):
    if not values:
        raise ValueError('empty values')
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return max(counts.keys(), key=lambda k: (counts[k], k))

def max_frequency_only(values):
    if not values:
        raise ValueError('empty values')
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return max(counts.values())

def tree_count_rec(root):
    if root is None:
        return 0
    return 1 + tree_count_rec(root['left']) + tree_count_rec(root['right'])

def tree_count_stack(root):
    if root is None:
        return 0
    count = 0
    stack = [root]
    while stack:
        node = stack.pop()
        count += 1
        if node['left'] is not None:
            stack.append(node['left'])
        if node['right'] is not None:
            stack.append(node['right'])
    return count

def tree_count_bfs(root):
    if root is None:
        return 0
    queue = [root]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        if node['left'] is not None:
            queue.append(node['left'])
        if node['right'] is not None:
            queue.append(node['right'])
    return len(queue)

def tree_leaf_count_wrong(root):
    if root is None:
        return 0
    if root['left'] is None and root['right'] is None:
        return 1
    return tree_leaf_count_wrong(root['left']) + tree_leaf_count_wrong(root['right'])

def tree_left_spine_len(root):
    count = 0
    cur = root
    while cur is not None:
        count += 1
        cur = cur['left']
    return count

def tree_height_rec(root):
    if root is None:
        return 0
    return 1 + max(tree_height_rec(root['left']), tree_height_rec(root['right']))

def tree_height_bfs(root):
    if root is None:
        return 0
    level = [root]
    height = 0
    while level:
        height += 1
        nxt = []
        for node in level:
            if node['left'] is not None:
                nxt.append(node['left'])
            if node['right'] is not None:
                nxt.append(node['right'])
        level = nxt
    return height

def tree_height_stack(root):
    if root is None:
        return 0
    best = 0
    stack = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > best:
            best = depth
        if node['left'] is not None:
            stack.append((node['left'], depth + 1))
        if node['right'] is not None:
            stack.append((node['right'], depth + 1))
    return best

def tree_min_depth_rec(root):
    if root is None:
        return 0
    if root['left'] is None:
        return 1 + tree_min_depth_rec(root['right'])
    if root['right'] is None:
        return 1 + tree_min_depth_rec(root['left'])
    return 1 + min(tree_min_depth_rec(root['left']), tree_min_depth_rec(root['right']))

def tree_height_edges(root):
    if root is None:
        return -1
    return 1 + max(tree_height_edges(root['left']), tree_height_edges(root['right']))

def tree_sum_rec(root):
    if root is None:
        return 0
    return root['val'] + tree_sum_rec(root['left']) + tree_sum_rec(root['right'])

def tree_sum_stack(root):
    if root is None:
        return 0
    total = 0
    stack = [root]
    while stack:
        node = stack.pop()
        total += node['val']
        if node['left'] is not None:
            stack.append(node['left'])
        if node['right'] is not None:
            stack.append(node['right'])
    return total

def tree_sum_bfs(root):
    if root is None:
        return 0
    total = 0
    queue = [root]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        total += node['val']
        if node['left'] is not None:
            queue.append(node['left'])
        if node['right'] is not None:
            queue.append(node['right'])
    return total

def tree_leaf_sum(root):
    if root is None:
        return 0
    if root['left'] is None and root['right'] is None:
        return root['val']
    return tree_leaf_sum(root['left']) + tree_leaf_sum(root['right'])

def tree_max_val(root):
    if root is None:
        return 0
    best = root['val']
    stack = [root]
    while stack:
        node = stack.pop()
        if node['val'] > best:
            best = node['val']
        if node['left'] is not None:
            stack.append(node['left'])
        if node['right'] is not None:
            stack.append(node['right'])
    return best

def preorder_rec_concat(root):
    if root is None:
        return []
    return [root['val']] + preorder_rec_concat(root['left']) + preorder_rec_concat(root['right'])

def preorder_stack(root):
    if root is None:
        return []
    out = []
    stack = [root]
    while stack:
        node = stack.pop()
        out.append(node['val'])
        if node['right'] is not None:
            stack.append(node['right'])
        if node['left'] is not None:
            stack.append(node['left'])
    return out

def preorder_rec_acc(root):
    out = []
    def walk(node):
        if node is None:
            return
        out.append(node['val'])
        walk(node['left'])
        walk(node['right'])
    walk(root)
    return out

def inorder_rec_concat(root):
    if root is None:
        return []
    return inorder_rec_concat(root['left']) + [root['val']] + inorder_rec_concat(root['right'])

def postorder_rec_concat(root):
    if root is None:
        return []
    return postorder_rec_concat(root['left']) + postorder_rec_concat(root['right']) + [root['val']]

def leaf_count_rec(root):
    if root is None:
        return 0
    if root['left'] is None and root['right'] is None:
        return 1
    return leaf_count_rec(root['left']) + leaf_count_rec(root['right'])

def leaf_count_stack(root):
    if root is None:
        return 0
    leaves = 0
    stack = [root]
    while stack:
        node = stack.pop()
        if node['left'] is None and node['right'] is None:
            leaves += 1
        else:
            if node['left'] is not None:
                stack.append(node['left'])
            if node['right'] is not None:
                stack.append(node['right'])
    return leaves

def leaf_count_bfs(root):
    if root is None:
        return 0
    leaves = 0
    queue = [root]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        left = node['left']
        right = node['right']
        if left is None and right is None:
            leaves += 1
        if left is not None:
            queue.append(left)
        if right is not None:
            queue.append(right)
    return leaves

def internal_node_count_rec(root):
    if root is None or (root['left'] is None and root['right'] is None):
        return 0
    return 1 + internal_node_count_rec(root['left']) + internal_node_count_rec(root['right'])

def leaf_count_or_bug(root):
    if root is None:
        return 0
    here = 1 if (root['left'] is None or root['right'] is None) else 0
    return here + leaf_count_or_bug(root['left']) + leaf_count_or_bug(root['right'])

def rle_encode_for(text):
    if not text:
        return []
    out = []
    cur = text[0]
    cnt = 1
    for ch in text[1:]:
        if ch == cur:
            cnt += 1
        else:
            out.append([cur, cnt])
            cur = ch
            cnt = 1
    out.append([cur, cnt])
    return out

def rle_encode_while(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        j = i + 1
        while j < n and text[j] == text[i]:
            j += 1
        out.append([text[i], j - i])
        i = j
    return out

def rle_encode_tail(text):
    out = []
    for ch in text:
        if out and out[-1][0] == ch:
            out[-1][1] += 1
        else:
            out.append([ch, 1])
    return out

def rle_count_first(text):
    out = []
    for ch in text:
        if out and out[-1][1] == ch:
            out[-1][0] += 1
        else:
            out.append([1, ch])
    return out

def global_counts_pairs(text):
    counts = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    return [[k, v] for k, v in counts.items()]

def nibble_to_hex_index(n):
    if n < 0 or n > 15:
        raise ValueError('nibble out of range')
    return '0123456789abcdef'[n]

def nibble_to_hex_chr(n):
    if n < 0 or n > 15:
        raise ValueError('nibble out of range')
    if n < 10:
        return chr(48 + n)
    return chr(87 + n)

def nibble_to_hex_dict(n):
    table = {0: '0', 1: '1', 2: '2', 3: '3', 4: '4', 5: '5', 6: '6', 7: '7', 8: '8', 9: '9', 10: 'a', 11: 'b', 12: 'c', 13: 'd', 14: 'e', 15: 'f'}
    if n not in table:
        raise ValueError('nibble out of range')
    return table[n]

def nibble_to_hex_upper(n):
    if n < 0 or n > 15:
        raise ValueError('nibble out of range')
    return '0123456789ABCDEF'[n]

def nibble_to_dec_str(n):
    if n < 0 or n > 15:
        raise ValueError('nibble out of range')
    return str(n)

def bin_str_builtin(bits):
    if not bits or any(c not in '01' for c in bits):
        raise ValueError('invalid binary string')
    return int(bits, 2)

def bin_str_horner(bits):
    if not bits:
        raise ValueError('invalid binary string')
    val = 0
    for c in bits:
        if c == '0':
            val = val * 2
        elif c == '1':
            val = val * 2 + 1
        else:
            raise ValueError('invalid binary string')
    return val

def bin_str_powers(bits):
    if not bits or any(c not in '01' for c in bits):
        raise ValueError('invalid binary string')
    total = 0
    for idx, ch in enumerate(reversed(bits)):
        if ch == '1':
            total += 1 << idx
    return total

def bin_str_lsb_first(bits):
    if not bits or any(c not in '01' for c in bits):
        raise ValueError('invalid binary string')
    return sum((1 << idx) for idx, ch in enumerate(bits) if ch == '1')

def bin_str_popcount(bits):
    if not bits or any(c not in '01' for c in bits):
        raise ValueError('invalid binary string')
    return bits.count('1')

def caesar_lower_ord(text, shift):
    out = []
    s = shift % 26
    for ch in text:
        if 'a' <= ch <= 'z':
            out.append(chr(97 + (ord(ch) - 97 + s) % 26))
        else:
            out.append(ch)
    return ''.join(out)

def caesar_lower_table(text, shift):
    alpha = 'abcdefghijklmnopqrstuvwxyz'
    s = shift % 26
    shifted = alpha[s:] + alpha[:s]
    mapping = dict(zip(alpha, shifted))
    return ''.join(mapping.get(ch, ch) for ch in text)

def caesar_lower_while(text, shift):
    alpha = 'abcdefghijklmnopqrstuvwxyz'
    s = shift % 26
    out = []
    i = 0
    while i < len(text):
        pos = alpha.find(text[i])
        if pos >= 0:
            out.append(alpha[(pos + s) % 26])
        else:
            out.append(text[i])
        i += 1
    return ''.join(out)

def caesar_lower_backward(text, shift):
    out = []
    s = (-shift) % 26
    for ch in text:
        if 'a' <= ch <= 'z':
            out.append(chr(97 + (ord(ch) - 97 + s) % 26))
        else:
            out.append(ch)
    return ''.join(out)

def caesar_both_cases(text, shift):
    out = []
    s = shift % 26
    for ch in text:
        if 'a' <= ch <= 'z':
            out.append(chr(97 + (ord(ch) - 97 + s) % 26))
        elif 'A' <= ch <= 'Z':
            out.append(chr(65 + (ord(ch) - 65 + s) % 26))
        else:
            out.append(ch)
    return ''.join(out)

def int_to_bin_builtin(n):
    if n < 0:
        raise ValueError('negative n')
    return bin(n)[2:]

def int_to_bin_while(n):
    if n < 0:
        raise ValueError('negative n')
    if n == 0:
        return '0'
    bits = []
    cur = n
    while cur > 0:
        cur, rem = divmod(cur, 2)
        bits.append('1' if rem else '0')
    bits.reverse()
    return ''.join(bits)

def int_to_bin_rec(n):
    if n < 0:
        raise ValueError('negative n')
    if n < 2:
        return str(n)
    return int_to_bin_rec(n // 2) + str(n % 2)

def int_to_bin_prefixed(n):
    if n < 0:
        raise ValueError('negative n')
    return bin(n)

def int_to_bin_lsb(n):
    if n < 0:
        raise ValueError('negative n')
    if n == 0:
        return '0'
    bits = []
    cur = n
    while cur > 0:
        bits.append(str(cur % 2))
        cur //= 2
    return ''.join(bits)

def score_grade_branches(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    if score >= 90:
        return 'A'
    if score >= 80:
        return 'B'
    if score >= 70:
        return 'C'
    if score >= 60:
        return 'D'
    return 'F'

def score_grade_table(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    for cutoff, letter in ((90, 'A'), (80, 'B'), (70, 'C'), (60, 'D')):
        if score >= cutoff:
            return letter
    return 'F'

def score_grade_bucket(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    buckets = ('F', 'F', 'F', 'F', 'F', 'F', 'D', 'C', 'B', 'A', 'A')
    return buckets[score // 10]

def score_grade_ascending(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    if score < 60:
        return 'F'
    if score < 70:
        return 'D'
    if score < 80:
        return 'C'
    if score < 90:
        return 'B'
    return 'A'

def score_grade_strict(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    if score > 90:
        return 'A'
    if score > 80:
        return 'B'
    if score > 70:
        return 'C'
    if score > 60:
        return 'D'
    return 'F'

def score_pass_fail(score):
    if score < 0 or score > 100:
        raise ValueError('score out of range')
    return 'PASS' if score >= 60 else 'FAIL'

def digit_word_tuple(d):
    if d < 0 or d > 9:
        raise ValueError('invalid digit')
    return ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')[d]

def digit_word_dict(d):
    words = {0: 'zero', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'}
    if d not in words:
        raise ValueError('invalid digit')
    return words[d]

def digit_word_split(d):
    if d < 0 or d > 9:
        raise ValueError('invalid digit')
    return 'zero one two three four five six seven eight nine'.split()[d]

def digit_word_title(d):
    if d < 0 or d > 9:
        raise ValueError('invalid digit')
    return ('Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine')[d]

def digit_word_shifted(d):
    if d < 0 or d > 9:
        raise ValueError('invalid digit')
    return ('one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'zero')[d]

def chunk_list_slice(values, size):
    if size <= 0:
        raise ValueError('size must be positive')
    return [values[i:i + size] for i in range(0, len(values), size)]

def chunk_list_while(values, size):
    if size <= 0:
        raise ValueError('size must be positive')
    chunks = []
    idx = 0
    while idx < len(values):
        chunks.append(values[idx:idx + size])
        idx += size
    return chunks

def chunk_list_for(values, size):
    if size <= 0:
        raise ValueError('size must be positive')
    chunks = []
    cur = []
    for v in values:
        cur.append(v)
        if len(cur) == size:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks

def chunk_list_full_only(values, size):
    if size <= 0:
        raise ValueError('size must be positive')
    return [values[i:i + size] for i in range(0, len(values) - size + 1, size)]

def sliding_windows_stride_one(values, size):
    if size <= 0:
        raise ValueError('size must be positive')
    return [values[i:i + size] for i in range(len(values) - size + 1)]

def nested_get_for(data, path, default):
    cur = data
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur

def nested_get_while(data, path, default):
    cur = data
    i = 0
    while i < len(path):
        if type(cur) is not dict or path[i] not in cur:
            return default
        cur = cur[path[i]]
        i += 1
    return cur

def nested_get_rec(data, path, default):
    if not path:
        return data
    if not isinstance(data, dict) or path[0] not in data:
        return default
    return nested_get_rec(data[path[0]], path[1:], default)

def nested_get_falsy_bug(data, path, default):
    cur = data
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
        if not cur:
            return default
    return cur

def nested_get_first_key(data, path, default):
    if not path:
        return data
    return data.get(path[0], default) if isinstance(data, dict) else default

def rle_decode_gen(pairs):
    for _, cnt in pairs:
        if cnt < 0:
            raise ValueError('negative count')
    return ''.join(ch * cnt for ch, cnt in pairs)

def rle_decode_for(pairs):
    out = []
    for pair in pairs:
        ch, cnt = pair[0], pair[1]
        if cnt < 0:
            raise ValueError('negative count')
        for _ in range(cnt):
            out.append(ch)
    return ''.join(out)

def rle_decode_while(pairs):
    res = ''
    i = 0
    while i < len(pairs):
        ch, cnt = pairs[i][0], pairs[i][1]
        if cnt < 0:
            raise ValueError('negative count')
        res += ch * cnt
        i += 1
    return res

def rle_decode_once(pairs):
    for _, cnt in pairs:
        if cnt < 0:
            raise ValueError('negative count')
    return ''.join(ch for ch, cnt in pairs if cnt > 0)

def rle_decoded_length(pairs):
    for _, cnt in pairs:
        if cnt < 0:
            raise ValueError('negative count')
    return sum(len(ch) * cnt for ch, cnt in pairs)

def sign_int_branches(x):
    if x < 0:
        return -1
    if x > 0:
        return 1
    return 0

def sign_int_bool_diff(x):
    return int(x > 0) - int(x < 0)

def sign_int_abs_div(x):
    return 0 if x == 0 else x // abs(x)

def sign_zero_as_pos(x):
    return -1 if x < 0 else 1

def abs_int_value(x):
    return -x if x < 0 else x
