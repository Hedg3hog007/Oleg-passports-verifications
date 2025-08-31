from rapidfuzz import fuzz

def check(n1, n2):
    num1 = str(n1)
    num2 = str(n2)
    return fuzz.partial_ratio(num1, num2)

print(check(4000041995742, 40000419957421))
print(check(4000041995888,4000041995868))
print(check(4000041995888,4000041995838111))

print('\n')
print(check(4000041565264,4000041995626))
print(check(4000041565255,4000041995625))
print(check(4000041995667,4000041995574))