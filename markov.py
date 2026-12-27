import random
from bpe import BPETokenizer


class model:
    def __init__(self, num_merges=5):
        self.hashset=set()
        self.bpe = BPETokenizer(num_merges=num_merges)

    @staticmethod
    def _count_transitions(table, seq, order):
        for i in range(len(seq) - order):
            context = tuple(seq[i:i + order])
            nxt = seq[i + order]
            counts = table.setdefault(context, {})
            counts[nxt] = counts.get(nxt, 0) + 1

    def train(self, datas: list[str]):
        datas = [i.replace('\n', '') for i in datas]
        for i in datas:
            self.hashset.add(i)
        self.bpe.train(datas)
        tokenized = [self.bpe.encode(d) for d in datas]

        ct = 2
        self.forward = {'\n': 1}
        self.backward = {1: '\n'}
        for line in tokenized:
            for tok in line:
                if tok not in self.forward:
                    self.forward[tok] = ct
                    self.backward[ct] = tok
                    ct += 1
        self.l = ct

        # p1/p2/p3/p4 分别保存 1/2/3/4 阶上下文到下一 token 计数的映射。
        # 每阶用各自的 BOS(0) 补齐开头，补齐的 0 之间不产生额外转移。
        self.p1 = {}
        self.p2 = {}
        self.p3 = {}
        self.p4 = {}
        for line in tokenized:
            ids = [self.forward[t] for t in line]
            self._count_transitions(self.p1, [0] + ids + [1], 1)
            self._count_transitions(self.p2, [0, 0] + ids + [1], 2)
            self._count_transitions(self.p3, [0, 0, 0] + ids + [1], 3)
            self._count_transitions(self.p4, [0, 0, 0, 0] + ids + [1], 4)

    def run(self, echo=True):
        tries = 0
        while True:
            s = self._generate(200, echo=echo)
            tries += 1
            if s not in self.hashset or tries >= 200:
                self.hashset.add(s)
                if echo:
                    print('- '+s)
                return s + '\n'
    def _next_probs(self, history):
        probs = {}
        total_weight = 0
        for order, weight, table in ((1, 1, self.p1),
                                     (2, 3, self.p2),
                                     (3, 3, self.p3),
                                     (4, 1, self.p4)):
            counts = table.get(tuple(history[-order:]))
            if not counts:
                continue
            total = sum(counts.values())
            total_weight += weight
            for tok, cnt in counts.items():
                probs[tok] = probs.get(tok, 0.0) + weight * cnt / total
        if total_weight:
            for tok in probs:
                probs[tok] /= total_weight
        return probs

    def _generate(self, maxlen, echo=True):
        s = ""
        history = [0, 0, 0, 0]
        while len(s) < maxlen:
            probs = self._next_probs(history)
            if not probs:
                raise RuntimeError("没有可用的转移概率")
            nxt = random.choices(list(probs), weights=list(probs.values()))[0]
            if nxt == 1:
                break
            tok = self.backward[nxt]
            if echo:
                print(tok, end="")
            s += tok
            history = history[1:] + [nxt]
        if echo:
            print()
        return s
