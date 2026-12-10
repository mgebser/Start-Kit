"""
pyTaskScheduler.py — Default naive Python Task Scheduler.

Greedily assigns unassigned tasks to free agents in iteration order.
"""
import MAPF

# Import clingo library and frequent clingo symbol types
import clingo
from clingo import Function, Number, String, Tuple_

# File for logging static environment information
environment_file = "python/user_scheduler/log/environment.lp"

# Folder and file prefix for logging states at calls to plan
log_folder = "python/user_scheduler/log/"
log_prefix = "plan_"

# Scheduler encoding file
scheduler_file = "python/user_scheduler/scheduler.lp"

class pyTaskScheduler:
    def __init__(self):
        self.env = None
        self.free_agents = set()
        self.free_tasks = set()
        self.plan_calls = 0 # track number of calls to plan function
        self.clingo_free_agents = set() # for reproducing default schedule(s)
        self.clingo_free_tasks = set()
        self.clingo_schedule = list()

    def initialize(self, preprocess_time_limit: int):
        global environment_file
        with open(environment_file, "w") as f: # write environment information into facts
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

    def on_model(self, m): # record clingo model
        self.clingo_free_agents.clear()
        self.clingo_free_tasks.clear()
        self.clingo_schedule.clear()

        for atom in m.symbols(shown=True):
            args = atom.arguments
            if atom.name == "schedule": self.clingo_schedule.insert(args[0].number, args[1].number)
            elif atom.name == "free_agent":
#                self.clingo_schedule.insert(args[0].number, -1)
                self.clingo_free_agents.add(args[0].number)
            elif atom.name == "free_task": self.clingo_free_tasks.add(args[0].number)

    def task_comment(self, header: String) -> String:
        res = header
        res += "% " + "task_id(task).\n"
        res += "% " + "locations(task,index,location).\n"
        res += "% " + "agent_assigned(task,agent). % only produced if task is assigned\n"
        res += "% " + "idx_next_loc(task,index). % only produced if task is assigned\n"
        return res

    def state_comment(self, header: String, prefix: String) -> String:
        res = header
        res += "% " + prefix + "location(agent,location).\n"
        res += "% " + prefix + "timestep(agent,timestep).\n"
        res += "% " + prefix + "orientation(agent,orientation).\n"
        res += "% " + prefix + "counter(agent,count,maxCount).\n"
        res += "% " + prefix + "delay(agent,minDelay,maxDelay,inDelay).\n"
        return res

    def state_facts(self, agent: int, prefix: String, state) -> String:
        agt = str(agent)
        res = prefix + f"location({agt},{str(state.location)}).\n"
        res += prefix + f"timestep({agt},{str(state.timestep)}).\n"
        res += prefix + f"orientation({agt},{str(state.orientation)}).\n"
        res += prefix + f"counter({agt},{state.counter.count},{state.counter.maxCount}).\n"
        res += prefix + f"delay({agt},{state.delay.minDelay},{state.delay.maxDelay},{int(state.delay.inDelay)}).\n"
        return res

    def plan(self, time_limit: int) -> list:
        global log_folder, log_prefix
        self.plan_calls += 1
        log_prog = log_prefix + str(self.plan_calls)
        log_file = log_folder + log_prog + ".lp"

        with open(log_file, "w") as f: # write available state information into facts
            f.write(f"% time limit: {time_limit} ms\n")
            f.write(f"#program {log_prog}.\n")
            f.write(f"system_timestep({self.env.system_timestep}).\n")
            f.write(f"curr_timestep({self.env.curr_timestep}).\n")

            for t in range(len(self.env.new_tasks)): f.write(f"new_task({self.env.new_tasks[t]}).\n")

            for a in range(len(self.env.new_freeagents)): f.write(f"new_freeagents({self.env.new_freeagents[a]}).\n")

            f.write(self.task_comment("% Task Pool:\n"))
            for t in range(len(self.env.task_pool)):
                task = self.env.task_pool[t]
                if task.t_completed == -1 and task.t_revealed == 0:
                    f.write(f"task_id({task.task_id}).\n")
                    for l in range(len(task.locations)):
                        f.write(f"locations({task.task_id},{l},{task.locations[l]}).\n")
                    if task.agent_assigned != -1:
                        f.write(f"agent_assigned({task.task_id},{task.agent_assigned}).\n")
                        f.write(f"idx_next_loc({task.task_id},{task.idx_next_loc}).\n")

            for a in range(len(self.env.staged_actions)):
                f.write(f"% Agent {a}: {self.env.staged_actions[a]}\n")
                for s in range(len(self.env.staged_actions[a])):
                    act = self.env.staged_actions[a][s]
                    f.write(f"staged_actions({str(a)},{str(s)},{str(act.value)}).\n")

            f.write(self.state_comment("% System States:\n", "system_"))
            for a in range(len(self.env.system_states)): f.write(self.state_facts(a, "system_", self.env.system_states[a]))
            f.write(self.state_comment("% Current States:\n", "curr_"))
            for a in range(len(self.env.curr_states)): f.write(self.state_facts(a, "curr_", self.env.curr_states[a]))

        # default scheduler implementation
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

        # reconstruct default schedule(s) using clingo
        ctl = clingo.Control()
        ctl.load(environment_file)
        ctl.load(log_file)
        ctl.load(scheduler_file)
        ctl.ground([("base", []), ("environment", []), (log_prog, [])])
        ctl.solve(on_model = self.on_model)

        with open(log_file, "a") as f: # verify reconstructed default schedule(s)
            ok = True
            for a in self.free_agents:
                if a in self.clingo_free_agents: self.clingo_free_agents.discard(a)
                else: ok = False
            if self.clingo_free_agents: ok = False
            f.write(f"% Free Agents match? {ok}\n")

            ok = True
            for t in self.free_tasks:
                if t in self.clingo_free_tasks: self.clingo_free_tasks.discard(t)
                else: ok = False
            if self.clingo_free_tasks: ok = False
            f.write(f"% Free Tasks match? {ok}\n")

            if self.clingo_schedule == schedule: ok = True
            else: ok = False
            f.write(f"% Schedules match? {ok}\n")

        # return schedule
        return self.clingo_schedule
