"""
pyTaskScheduler.py — Default naive Python Task Scheduler.

Greedily assigns unassigned tasks to free agents in iteration order.
"""
import MAPF

# Import clingo library and frequent clingo symbol types
import clingo
from clingo import Function, Number, String, Tuple_

# File for printing static environment information
environment_file = "python/environment.lp"

class pyTaskScheduler:
    def __init__(self):
        self.env = None
        self.free_agents = set()
        self.free_tasks = set()

    def initialize(self, preprocess_time_limit: int):
        global environment_file
        with open(environment_file, "w") as f: # write environment information into fact
            f.write(f"% preprocess time limit: {preprocess_time_limit} ms\n")
            f.write("#program environment.\n")

            f.write(f"num_of_agents({self.env.num_of_agents}).\n")
            f.write(f"rows({self.env.rows}).\n")
            f.write(f"cols({self.env.cols}).\n")
            f.write(f"map_name(\"{self.env.map_name}\").\n")
            for r in range(self.env.rows):
                for c in range(self.env.cols):
                    f.write(f"map({r},{c},{self.env.map[r*self.env.cols+c]}).\n")

            f.write(f"min_planner_communication_time({self.env.min_planner_communication_time}).\n")
            f.write(f"action_time({self.env.action_time}).\n")
            f.write(f"max_counter({self.env.max_counter}).\n")

    def plan(self, time_limit: int) -> list:
        self.free_agents.update(self.env.new_freeagents)
        self.free_tasks.update(self.env.new_tasks)

        schedule = list(self.env.curr_task_schedule)
        assigned_agents = []
        assigned_tasks = []

        for agent_id in sorted(self.free_agents):
            if not self.free_tasks:
                break
            task_id = min(self.free_tasks)  # pick lowest available task id
            schedule[agent_id] = task_id
            assigned_agents.append(agent_id)
            assigned_tasks.append(task_id)
            self.free_tasks.discard(task_id)

        for a in assigned_agents:
            self.free_agents.discard(a)

        return schedule
