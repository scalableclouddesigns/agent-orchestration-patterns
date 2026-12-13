"""Lesson 11: a travel agent with multiple tools and a Gradio chat UI.

Reuses lesson 10's agent <-> ToolNode graph with more tools: Tavily web search, the
current date, flight search and hotel search. The --ui flag launches a Gradio chat that
streams graph updates.

Amadeus shut down its free Self-Service APIs on 17 July 2026. The course's Amadeus
tools are kept as written, but when AMADEUS_CLIENT_ID / AMADEUS_CLIENT_SECRET are not
set, mock tools with the same names and arguments replace them (sample data, not real
prices), so the graph still runs end to end.

Install with: pip install -r 04-LANGGRAPH/requirements.txt (separate venv from Modules 01-03)
Requires OPENAI_API_KEY and TAVILY_API_KEY in .env. Amadeus keys are optional (see above).

Run from the repo root:
    python 04-LANGGRAPH/11-TRAVEL-AGENT/travel_agent.py          # all demos
    python 04-LANGGRAPH/11-TRAVEL-AGENT/travel_agent.py --ui     # Gradio chat UI
"""

import argparse
import operator
import os
import uuid
from datetime import date
from typing import Annotated, Literal, Sequence, TypedDict

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

load_dotenv()
openai_api_key = os.environ["OPENAI_API_KEY"]  # fails fast if the key is missing
tavily_api_key = os.environ["TAVILY_API_KEY"]  # TavilySearchResults reads it from the environment

# --- Setup repeated from lesson 10 -----------------------------------------------------

llm = ChatOpenAI(model = "gpt-4.1-mini", temperature = 0, streaming = True)  # listed for shutdown on 14 Jan 2027; replacement: gpt-6-luna


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]  # reducer appends new messages


tavily_search_tool = TavilySearchResults(max_results = 3)  # deprecated in favour of langchain-tavily; kept as in the course


@tool
def get_current_date_tool():
    """Returns the current date in 'YYYY-MM-DD' format. Useful for finding flights/hotels relative to today."""
    return date.today().isoformat()


def make_call_model_with_tools(tools: list):
    def call_model_with_tools(state: AgentState):
        print("DEBUG: Entering call_model_with_tools node")
        model_with_tools = llm.bind_tools(tools)
        response = model_with_tools.invoke(state["messages"])
        return {"messages": [response]}

    return call_model_with_tools


def should_continue(state: AgentState) -> Literal["action", "__end__"]:
    """Determines the next step: continue with tools or end."""
    print("DEBUG: Entering should_continue node")
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and hasattr(last_message, "tool_calls") and last_message.tool_calls:
        print("DEBUG: Decision: continue (route to action)")
        return "action"
    else:
        print("DEBUG: Decision: end (route to END)")
        return END


def build_graph_one_tool(tools_list):
    graph_one_tool = StateGraph(AgentState)
    graph_one_tool.add_node("agent", make_call_model_with_tools(tools_list))
    graph_one_tool.add_node("action", ToolNode(tools_list))
    graph_one_tool.set_entry_point("agent")
    graph_one_tool.add_conditional_edges("agent", should_continue, {"action": "action", END: END})
    graph_one_tool.add_edge("action", "agent")
    app = graph_one_tool.compile()
    print(app.get_graph().draw_mermaid())  # the notebook renders a PNG instead
    return app


def app_call(app, messages):
    final_state = app.invoke({"messages": [HumanMessage(content=messages)]})
    for i in final_state["messages"]:
        print(f"--- {i.type} ---")
        print(i.content)
        if i.additional_kwargs != {}:
            print(i.additional_kwargs)
    return final_state["messages"][-1].content, final_state


def print_output(output, history):
    print("\n==================== OUTPUT ====================")
    print(output)
    print("\n==================== HISTORY ===================")
    print(history)


# --- Amadeus client (course code; Self-Service API shut down 17 July 2026) -------------

# Course used os.environ[...] here, which fails without keys. Missing keys now switch
# the travel tools to mock data.
amadeus_api_key = os.getenv("AMADEUS_CLIENT_ID")
amadeus_api_secret = os.getenv("AMADEUS_CLIENT_SECRET")
USE_AMADEUS = bool(amadeus_api_key and amadeus_api_secret)

amadeus_client = None
if USE_AMADEUS:
    from amadeus import Client

    amadeus_client = Client(
        client_id = amadeus_api_key,
        client_secret = amadeus_api_secret,
        hostname = "test",  # Start with the test environment
    )


@tool
def search_flights_tool(
    origin_code: str,
    destination_code: str,
    departure_date: str,
    return_date: str | None = None,
    adults: int = 1,
    travel_class: str = "ECONOMY",
    currency: str = "USD",
    max_offers: int = 5,
):
    """
    Searches live flight prices and availability via Amadeus Flight Offers Search API.
    Required:
        origin_code, destination_code – IATA airport/city codes (e.g., 'YYZ', 'LHR')
        departure_date – 'YYYY-MM-DD'
    Optional:
        return_date – for round‑trips; omit for one‑way
        adults – number of adult passengers (default 1)
        travel_class – 'ECONOMY', 'PREMIUM_ECONOMY', 'BUSINESS', 'FIRST'
        currency – 3‑letter code for pricing (default USD)
        max_offers – how many offers to list back
    """
    print(
        f"DEBUG: Calling Amadeus Flight Search – "
        f"{origin_code}->{destination_code}, "
        f"Depart {departure_date}, Return {return_date}, "
        f"Adults {adults}, Class {travel_class}"
    )

    flight_search_params = {
        "originLocationCode": origin_code,
        "destinationLocationCode": destination_code,
        "departureDate": departure_date,
        "adults": adults,
        "travelClass": travel_class,
        "currencyCode": currency,
        "max": max_offers,
    }
    if return_date:
        flight_search_params["returnDate"] = return_date

    response = amadeus_client.shopping.flight_offers_search.get(**flight_search_params)

    if not response.data:
        return (
            f"No flight offers found for {origin_code} → {destination_code} on "
            f"{departure_date}{' (return '+return_date+')' if return_date else ''}."
        )

    results = []
    for offer in response.data[:max_offers]:
        price = offer["price"]["total"]
        airline = offer["validatingAirlineCodes"][0]
        itinerary = offer["itineraries"][0]
        segments = itinerary["segments"]
        first_leg = segments[0]
        last_leg = segments[-1]
        dep_time = first_leg["departure"]["at"][:16].replace("T", " ")
        arr_time = last_leg["arrival"]["at"][:16].replace("T", " ")
        duration = itinerary["duration"].replace("PT", "")
        results.append(f"{airline} | {dep_time} → {arr_time} | {duration} | {price} {currency}")

    return "Found flight options:\n- " + "\n- ".join(results)


@tool
def search_hotels_tool(city_code: str, check_in_date: str, check_out_date: str, adults: int = 1):
    """
    Searches for available hotel options in a specific city for given dates using Amadeus.
    Requires the IATA city code (e.g., 'PAR', 'BER') and dates in 'YYYY-MM-DD' format. Use get_current_date_tool first if dates are relative.
    """
    print(
        f"DEBUG: Calling Amadeus Hotel Search - City: {city_code}, Check-in: {check_in_date}, Check-out: {check_out_date}, Adults: {adults}"
    )
    # Find hotels by city
    hotel_list_response = amadeus_client.reference_data.locations.hotels.by_city.get(
        cityCode=city_code, radius=50, radiusUnit="KM"
    )

    if not hotel_list_response.data or len(hotel_list_response.data) == 0:
        return f"No hotels found listed in Amadeus for city code {city_code}."

    # Get hotel IDs from the response (limit to first 5 for offers search)
    hotel_ids = [hotel["hotelId"] for hotel in hotel_list_response.data[:5]]

    # Search for offers for these specific hotels
    hotel_offer_response = amadeus_client.shopping.hotel_offers_search.get(
        hotelIds=",".join(hotel_ids),
        checkInDate=check_in_date,
        checkOutDate=check_out_date,
        adults=adults,
        bestRateOnly=True,  # Try to get simpler results
    )

    if hotel_offer_response.data and len(hotel_offer_response.data) > 0:
        results = []
        for offer in hotel_offer_response.data[:5]:  # course comment said 3; the code shows up to 5
            hotel_name = offer.get("hotel", {}).get("name", "N/A")
            price = offer.get("offers", [{}])[0].get("price", {}).get("total", "N/A")
            currency = offer.get("offers", [{}])[0].get("price", {}).get("currency", "")
            results.append(f"Hotel: {hotel_name}, Price: {price} {currency} (approx)")
        return "Found hotel options:\n- " + "\n- ".join(results)
    else:
        return f"No available hotel offers found for the dates in {city_code} among the checked hotels."


# --- Mock travel tools (added for this repo, not part of the course) -------------------
# Same tool names and arguments, so the agent and graph are unchanged. Fixed sample data.

@tool("search_flights_tool")
def mock_search_flights_tool(
    origin_code: str,
    destination_code: str,
    departure_date: str,
    return_date: str | None = None,
    adults: int = 1,
    travel_class: str = "ECONOMY",
    currency: str = "USD",
    max_offers: int = 5,
):
    """
    Searches flight prices and availability (MOCK DATA: sample results, not live prices).
    Required:
        origin_code, destination_code – IATA airport/city codes (e.g., 'YYZ', 'LHR')
        departure_date – 'YYYY-MM-DD'
    Optional:
        return_date – for round‑trips; omit for one‑way
        adults – number of adult passengers (default 1)
        travel_class – 'ECONOMY', 'PREMIUM_ECONOMY', 'BUSINESS', 'FIRST'
        currency – 3‑letter code for pricing (default USD)
        max_offers – how many offers to list back
    """
    print(f"DEBUG: MOCK flight search – {origin_code}->{destination_code}, Depart {departure_date}, "
          f"Return {return_date}, Adults {adults}, Class {travel_class}")
    results = []
    for i in range(min(max_offers, 3)):
        price = (420 + 135 * i) * adults
        dep_hour = 7 + 3 * i
        results.append(f"MOCK-AIR-{i + 1} | {departure_date} {dep_hour:02d}:00 → {departure_date} {dep_hour + 7 + i:02d}:{15 * i:02d} "
                       f"| {7 + i}H{15 * i:02d}M | {price:.2f} {currency}")
    return ("MOCK DATA (Amadeus Self-Service API retired; not real flights or prices). Found flight options:\n- "
            + "\n- ".join(results))


@tool("search_hotels_tool")
def mock_search_hotels_tool(city_code: str, check_in_date: str, check_out_date: str, adults: int = 1):
    """
    Searches for available hotel options in a specific city for given dates (MOCK DATA: sample results).
    Requires the IATA city code (e.g., 'PAR', 'BER') and dates in 'YYYY-MM-DD' format. Use get_current_date_tool first if dates are relative.
    """
    print(f"DEBUG: MOCK hotel search - City: {city_code}, Check-in: {check_in_date}, Check-out: {check_out_date}, Adults: {adults}")
    results = [f"Hotel: Mock {city_code} Hotel {i + 1}, Price: {180 + 60 * i} USD (approx)" for i in range(3)]
    return ("MOCK DATA (Amadeus Self-Service API retired; not real hotels or prices). Found hotel options:\n- "
            + "\n- ".join(results))


if not USE_AMADEUS:
    print("No Amadeus keys found: travel tools will return MOCK data")
    search_flights_tool = mock_search_flights_tool
    search_hotels_tool = mock_search_hotels_tool


# --- Gradio chat UI --------------------------------------------------------------------

def travel_agent_chat(app_travel_agent, user_input: str, history=None):
    # Course notes, kept as written:
    # - The graph has no checkpointer, so thread_id has no effect and `history` is not used:
    #   every message starts a new conversation.
    # - ChatInterface shows each yielded string as the whole reply, so chunks replace each other.
    tools_used = []
    stream = app_travel_agent.stream(
        {"messages": [HumanMessage(content=user_input)]},
        config={"recursion_limit": 15, "configurable": {"thread_id": str(uuid.uuid4())}},
    )

    # 1) Stream in tool calls and model tokens
    for chunk in stream:
        _, node = next(iter(chunk.items()))
        if isinstance(node, dict) and "messages" in node:
            for msg in node["messages"]:
                if isinstance(msg, ToolMessage):
                    if msg.name not in tools_used:
                        tools_used.append(msg.name)
                    yield f"\n\n **Tool:** {msg.name}\n{msg.content}\n\n—\n\n"
                elif isinstance(msg, AIMessage) and msg.content:
                    yield msg.content

    # 2) After streaming completes, yield a recap
    if tools_used:
        yield f"\n\n**Tools used this session:** {', '.join(tools_used)} \n\n — \n\n {msg.content}"


def launch_ui(app_travel_agent):
    import gradio as gr

    def chat_fn(user_input: str, history=None):
        # A generator function, so Gradio streams the yielded updates
        yield from travel_agent_chat(app_travel_agent, user_input, history)

    travel_chatbot_interface = gr.ChatInterface(
        fn = chat_fn,
        chatbot = gr.Chatbot(
            height = 650,
            label = "AI Travel Agent",
            buttons = ["copy"],  # course used show_copy_button=True and bubble_full_width=False (removed in Gradio 6)
            render_markdown = True,
        ),
        textbox = gr.Textbox(
            placeholder = "Plan your trip! Ask about attractions, flights, hotels...", container = False, scale = 7
        ),
        title = "✈️ LangGraph AI Travel Agent 🌍",
        description = "Your stateful travel assistant…",
        examples = [
            ["What are the top 3 tourist attractions in Tokyo (HND)?"],
            ["Find flights from London (LHR) to Paris (CDG) leaving next month for 4-day trip"],
            ["Book a hotel for 5 nights in NYC next month"],
        ],
        cache_examples = False,
    )
    travel_chatbot_interface.launch()


# --- Demos -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", action="store_true", help="launch the Gradio chat UI instead of the demos")
    args = parser.parse_args()

    # Practice-solution agent: all four tools (also the one the UI uses)
    full_tools = [tavily_search_tool, search_flights_tool, get_current_date_tool, search_hotels_tool]
    if args.ui:
        launch_ui(build_graph_one_tool(full_tools))
        return

    print("=== Flight search ===")
    app_flight_search = build_graph_one_tool([get_current_date_tool, search_flights_tool])
    output, history = app_call(app_flight_search,
                               "I want to go to Paris from Toronto for the first week of June. Can you find flight options for 2 adults?")
    print_output(output, history)

    print("\n=== Practice solution: hotel search ===")
    app_flight_search = build_graph_one_tool([get_current_date_tool, search_flights_tool, search_hotels_tool])
    output, history = app_call(app_flight_search,
                               "I want to go to NYC, find a hotel from 2025-10-01 to 2025-10-03. If you can't find a hotel, look for the nearest date")
    print_output(output, history)

    print("\n=== Travel booking agent: news + flights ===")
    app_travel_agent = build_graph_one_tool([tavily_search_tool, search_flights_tool, get_current_date_tool])
    output, history = app_call(app_travel_agent,
                               "I want the latest news about New York, I'm planning to visit from 2025-06-01 to 2025-06-04, leaving from Toronto. "
                               "Please fetch security and travel advisories, find the cheapest flight for one adult. Finally, format the combined output.")
    print(output)

    print("\n=== Practice solution: Paris in July ===")
    app_travel_agent = build_graph_one_tool(full_tools)
    output, history = app_call(app_travel_agent,
                               "I plan to visit Paris in July 2025, find flights to Paris from Toronto. Find best restaurants.")


if __name__ == "__main__":
    main()
