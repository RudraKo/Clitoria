from scoring import score_message, should_extract
from extraction import extract_memory
from memory import load_memory, save_memory, update_memory
from response import generate_response, load_history_from_memory

def main():
    print("🤖 Memory-Driven Chatbot initialized.")
    print("Type 'quit' or 'exit' to stop the chat.\n")

    # Load persisted memory
    my_memory = load_memory()

    # Phase 3: hydrate in-session history from recent_context so context
    # survives across restarts
    load_history_from_memory(my_memory)

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if user_input.lower() in ['quit', 'exit']:
            print("Goodbye!")
            break

        if not user_input:
            continue

        # 1. Score
        score = score_message(user_input)

        # 2. Extract specific patterns if threshold met
        extracted = {}
        if should_extract(score):
            extracted = extract_memory(user_input)
            
        # Update memory always (handles life phase, corrections, and extracted patterns)
        update_memory(my_memory, extracted, message=user_input)

        # 3. Generate response (also writes to recent_context internally)
        response = generate_response(user_input, my_memory)
        print(f"Bot: {response}\n")

        # 4. Save after every turn (captures recent_context + any new patterns)
        save_memory(my_memory)

if __name__ == "__main__":
    main()
