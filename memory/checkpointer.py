from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()

def get_checkpointer(): return memory 
