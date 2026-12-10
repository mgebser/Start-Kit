% Reproduce default schedule(s) of pyTaskScheduler.py by ASP encoding

agent(0..N) :- num_of_agents(N+1).

assigned_agent(A)    :- agent_assigned(T,A).
available_agent(A)   :- agent(A), not assigned_agent(A).
available_agent(A,X) :- available_agent(A),
                        X = #count{A' : available_agent(A'), A' < A}.

assigned_task(T)    :- agent_assigned(T,A).
available_task(T)   :- task_id(T), not assigned_task(T).
available_task(T,X) :- available_task(T),
                       X = #count{T' : available_task(T'), T' < T}.

schedule(A,T) :- agent_assigned(T,A).
schedule(A,T) :- available_agent(A,X), available_task(T,X).

free_agent(A) :- available_agent(A,X), not available_task(_,X).

free_task(T) :- available_task(T,X), not available_agent(_,X).

#show schedule/2.
#show free_agent/1.
#show free_task/1.
