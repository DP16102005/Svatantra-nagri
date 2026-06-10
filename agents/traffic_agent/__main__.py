"""Main runner for the Traffic Agent."""

import asyncio
import os
import structlog
from pathlib import Path
from dotenv import load_dotenv

from agents.shared.bigquery_client import BigQueryClient
from agents.shared.city_context import CityContext
from agents.shared.redis_client import RedisClient
from agents.shared.vertex_client import VertexClient
from agents.traffic_agent.agent import TrafficAgent, CYCLE_INTERVAL_S

# Load env
load_dotenv(Path(__file__).parent.parent.parent / ".env")

logger = structlog.get_logger(__name__)

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


async def main() -> None:
    """Run the traffic agent in a continuous loop."""
    logger.info("starting_traffic_agent", city_id=CITY_ID)
    
    ctx = CityContext.load(CITY_ID)
    redis = RedisClient()
    bq = BigQueryClient()
    vertex = VertexClient(redis_client=redis)
    
    agent = TrafficAgent(
        city_context=ctx,
        redis_client=redis,
        bq_client=bq,
        vertex_client=vertex,
    )
    
    while True:
        try:
            logger.info("traffic_agent_cycle_start")
            await agent.run_cycle()
            logger.info("traffic_agent_cycle_complete", next_run_in_s=CYCLE_INTERVAL_S)
        except Exception as exc:
            logger.error("traffic_agent_cycle_failed", error=str(exc))
            
        await asyncio.sleep(CYCLE_INTERVAL_S)


if __name__ == "__main__":
    asyncio.run(main())
