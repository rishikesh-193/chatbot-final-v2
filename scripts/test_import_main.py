import sys, os
sys.path.insert(0, os.path.abspath('chatbot'))
try:
    import main
    print("MAIN IMPORTED OK!")
except Exception as e:
    import traceback
    traceback.print_exc()
