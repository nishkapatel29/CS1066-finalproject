I am writing out the questions from my peer, and then the answer is following it. 

- How will you deal with planning methods of transportation? I'm not sure that I will add into account planning transportation methods. I feel like that would require a lot more calculations (travel time, selcting transportation, etc) on top of the complex route planning code, so I might leave that out of scope for this. I could maybe connect to an LLM to give rough estimates if needed, and have a UI option for picking car/bus. 
- What happens if people are going to a different location on a given day (out of given city)? I'll add in a more robust UI option for that, and making sure its clear when people need to travel to a different city in the middle and come back / end of the day. 
- What happens when I actually put in the itinerary - should be more clear in introduction? I'll make the UI more clear about what the thing is for in the description of the website, so people know from the beginning. Maybe move it off streamlit. 
- Do you think it's a good idea to keep military time? I think it's fair that military time might be too confusing. I'll add a UI option to have 1-12 hours with AM/PM options; that might be more user friendly. 
- I think the UI looks too AI generated. -- That's super fair. I made a rough mockup using AI, but I will continue to refine to make it more human-looking.
- Do you think you should bring the scope down to one day only? I feel like I might need to take the scope down to a one-day trip planner. I am worried that multiple days is too complex code and might take too long in terms of computer time. I will discuss more with my mentor about this and can also iterate with AI on how to best make something more within the timeframe of the class/resources of available computation.


Feedback from mentor: 

Hi Nishka,

Good instinct on the transportation methods - I think that is out of scope. Although it is an interesting question, I agree that you do not need to work on it unless you have lots of time.

Out of curiosity, are you worried about the computational demand because you have actually tried to run it with >10 locations, or is it just a theoretical concern for now? In my opinion it should not be a concern if there are only 10-12 locations, but let's discuss whenever we have a chance so I can hear more about it.

-George