import sys, os, asyncio
sys.path.insert(0, os.path.abspath('chatbot'))
sys.path.insert(0, os.path.abspath('.'))

from chatbot import CollegeAssistant

async def test():
    bot = CollegeAssistant()
    for q in ["legacy", "marri lakshman reddy", "who is marri laxman reddy"]:
        res = await bot.chat(q)
        print(f"\n=== Query: {q} ===")
        print("Target:", res.get("navigation_target"), "| URL:", res.get("navigation_url"))
        print("Answer:\n", res.get("answer"))

asyncio.run(test())
