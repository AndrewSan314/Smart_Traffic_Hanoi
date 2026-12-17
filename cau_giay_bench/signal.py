"""One-second clock, five-second decisions and protected intergreen sequence."""
from collections import deque


def focal(n):
    # Link order from ward-osmtls-joined.net.xml. The U-turn connections are unused.
    if n not in (2,3):
        raise ValueError(n)
    groups = [['r','s','s','s','l','l'],['r','s','s','l','l']]*2
    def render(axis, mode):
        result = ''
        for k, moves in enumerate(groups):
            for move in moves:
                if move=='r':
                    result += 'g'
                elif k%2 != axis or mode not in (move,'both'):
                    result += 'r'
                else:
                    result += 'g' if mode=='both' and move=='l' else 'G'
        return result
    if n==3:
        return [render(0,'l'),render(1,'both'),render(0,'s')]
    return [render(0,'both'),render(1,'both')]


def transition(a,b):
    # Keep only continuously permitted links (e.g. uncontrolled right turns).
    amber = ''.join('y' if x in 'Gg' and y not in 'Gg' else x for x,y in zip(a,b,strict=True))
    red = ''.join(x if x in 'Gg' and y in 'Gg' else 'r' for x,y in zip(a,b,strict=True))
    return amber,red


class Clock:
    def __init__(self,phases):
        self.phases = phases
        self.index = self.elapsed = self.lost = self.switches = 0
        self.pending = deque()
        self.green = [0]*len(phases)

    def ready(self):
        return not self.pending and self.elapsed>=10 and self.elapsed%5==0

    def request(self,index):
        if not self.ready() or not 0<=index<len(self.phases):
            raise ValueError('Invalid decision')
        if self.index==index:
            if self.elapsed>=60:
                raise ValueError('Maximum green reached')
            return
        y,r = transition(self.phases[self.index],self.phases[index])
        self.pending.extend([y]*3+[r]*2)
        self.switches += 1
        self.index, self.elapsed = index, 0

    def tick(self):
        if self.pending:
            self.lost += 1
            return self.pending.popleft()
        if self.elapsed>=60:
            raise ValueError('Missed forced change')
        self.elapsed += 1
        self.green[self.index] += 1
        return self.phases[self.index]


def schedule(clock,durations):
    return (clock.index+int(clock.elapsed>=durations[clock.index]))%len(durations)
