import os
import json
from openai import OpenAI
from dotenv import load_dotenv
from db_utils import get_connection, list_tables, get_table_schema, execute_query

# Load environment variables from .env file
load_dotenv()

# Initialize OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Define the tools
tools = [
    {
        "type": "function",
        "name": "list_tables",
        "description": "Get a list of all the table names in the database. This can be called first to understand the structure of the database",
        "parameters": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "type": "function",
        "name": "get_table_schema",
        "description": "Get the CREATE TABLE statement (schema) for a specific table. Call this to understand column names and types.",
        "parameters": {
            "type": "object",
            "properties": {
                "table_name":{
                    "type": "string",
                    "description": "The name of the table to get the schema for"
                }
            },
            "required": ["table_name"]
        }
    },
    {
        "type": "function",
        "name": "i",
        "description": "Execute a SQL SELECT query against the database. Returns the result or an error message.",
        "parameters": {
            "type": "object",
            "properties": {
                "query":{
                    "type": "string",
                    "description": "The SQL SELECT query to execute"
                }
            },
            "required": ["query"]
        }
    }
    
]


def run_agent(user_question):

    input_list = [
        {"role": "user", "content": user_question},
    ]

    instructions = (
        "You are a helpful SQL assistant. "
        "ALWAYS list tables first, then fetch schema for relevant tables. "
        "Only write SELECT queries. If you get a DB error, fix the query and retry."
    )

    while True:

        response = client.responses.create(
            model="gpt-5",
            instructions=instructions,
            tools=tools,
            input=input_list,
        )

        input_list += response.output
        
        function_calls = [item for item in response.output if item.type == "function_call"]

        if not function_calls:
            print(response.output_text)
            return response.output_text
        
        for call in function_calls:

            args = json.loads(call.arguments or "{}")

            if call.name == "list_tables":
                result = list_tables()
            
            elif call.name == "get_table_schema":
                result = get_table_schema(args["table_name"])
            
            elif call.name == "execute_query":
                result = execute_query(args["query"])
            
            else:
                result = {"error": f"Unknown tool: {call.name}"}
            
            input_list.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps({
                    "result": result
                })
            })

if __name__ == "__main__":
    run_agent("How many artists are there in total?")
