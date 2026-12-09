import sys
import os
import re

def check_file(rel_path):
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', rel_path)
    with open(p, 'r', encoding='utf-8') as f:
        return f.read()

# 1. Check Placement constants in lib/placements.ts
plac = check_file('lib/placements.ts')
print('=== PLACEMENTS VERIFICATION ===')
print('Has 81% highlight:', bool(re.search(r"value:\s*'81%'", plac)))
print('Has Palo Alto 58 LPA:', bool(re.search(r"58.*Palo Alto|Palo Alto.*58", plac, re.DOTALL)))
print('Has 2026 51 LPA Microsoft:', bool(re.search(r"year:\s*['\"]2026['\"].*?highestPackageLpa:\s*51", plac, re.DOTALL)))
print('Has Ravi Chandra:', bool(re.search(r"Ravi Chandra", plac)))

# 2. Check Faculty / HOD in lib/faculty.ts & lib/departments.ts
fac = check_file('lib/faculty.ts')
dept = check_file('lib/departments.ts')
print('\n=== HOD & LEADERSHIP VERIFICATION ===')
print('ECE HOD Dr. V. Thrimurthulu:', bool(re.search(r"Thrimurthulu", dept) or re.search(r"Thrimurthulu", fac)))
print('Aero HOD Algam Sai Kumar:', bool(re.search(r"Algam Sai Kumar", dept) or re.search(r"Algam Sai Kumar", fac)))
print('AIML HOD Dr. K Shiva Krishna:', bool(re.search(r"Shiva Krishna", dept) or re.search(r"Shiva Krishna", fac)))
print('Freshman HOD Dr. Ch. Achi Reddy:', bool(re.search(r"Achi Reddy", dept) or re.search(r"Achi Reddy", fac)))
print('Controller of Exams Prabhakar Reddy:', bool(re.search(r"Prabhakar Reddy", check_file('lib/examinations.ts'))))

