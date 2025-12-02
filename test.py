from datetime import datetime,UTC

def get_time_based_greeting():
    now = datetime.now()
    hour = now.hour

    if 5 <= hour < 12:
        return "Good Morning"
    elif 12 <= hour < 17:
        return "Good Afternoon"
    elif 17 <= hour < 21:
        return "Good Evening"
    else:
        return "Good Night"

# Example usage:
greeting = get_time_based_greeting()
print(greeting)