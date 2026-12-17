"""Lane form of Liao et al. equations (9), (11), (17); the caller supplies effective counts."""
def lane_scores(links, incoming, outlets, downstream):
    local = {lane: incoming.get(lane,0) - sum(downstream.get(o,0) for o in receivers)
             for lane,receivers in outlets.items()}
    return [sum(local[lane] for lane in dict.fromkeys(l for l,_ in phase)) for phase in links]


def choose(values,current,elapsed):
    n = len(values)
    return max(((current+k)%n for k in range(int(elapsed>=60),n)),key=values.__getitem__)
