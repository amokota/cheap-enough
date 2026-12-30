# Cheap Enough

A smaller AI model can cost ten times less. Is it good enough for your work? Most people try twenty questions, see that it "looks fine", and switch. Or they pay for a thousand test questions when a hundred would do.

Cheap Enough asks both models your own questions, a few at a time, and stops as soon as the answer is certain: **switch**, **keep the one you have**, or **too close to call**.

![Report of a real comparison](docs/screenshot.jpg)

## Does it work?

I replayed public results of 11 models on five sets of questions ([RouterBench](https://huggingface.co/datasets/withmartian/routerbench)). I chose the method on two sets. The table shows the other three: 149 pairs of models, each shuffled 60 times. The question was always "is the cheaper model at most 5 points worse?"

| Way of testing | Questions asked | Right answer | Wrong answer | Wrong when the gap is close to 5 points |
|---|---|---|---|---|
| **Cheap Enough** | **349** (half of the pairs: 149 or fewer) | 82.7% | 0.2% | **1.9%** |
| Look after every question, stop when it looks certain | 122 | 90.6% | 4.8% | **23.1%** |
| Always 300 questions | 300 | 76.6% | 0.2% | 2.0% |
| Always 500 questions | 500 | 81.5% | 0.2% | 1.9% |
| Always 700 questions | 700 | 83.8% | 0.1% | 1.3% |

The rest are "too close to call". To be right as often, a fixed test needs about 600 questions, so stopping early saves about 40%. The clear cases save far more. Stopping by eye is cheaper still, but near the limit it is wrong almost one time in four.

### On a real job

A small team wants to send car complaints to one of eight departments and asks: may a 4B model do it instead of a 9B one? Both ran on one laptop with Ollama, on 1,000 public complaints ([examples/routing.jsonl](examples/routing.jsonl)). The complaint's own component field counts as the right answer.

| Allowed drop | Answer | Questions used |
|---|---|---|
| 5 points | Too close to call | 1,000 |
| 10 points | Yes, switch | 560 |

Over all 1,000 questions the 9B model was right 84% of the time and the 4B model 79%. So a 5 point limit sits exactly on the true gap, and no honest test can decide that. The 5 point run came first. The 10 point run replays the same saved answers and shows what a wider limit costs; for your own decision, pick the limit before you see any results. The picture above is the [10 point report](docs/report.html).

## Use it

```
pip install -r requirements.txt
python -m cheap_enough questions.jsonl --now ollama/qwen3.5:9b --new ollama/qwen3.5:4b --check choice
```

`questions.jsonl` holds one question per line, taken from your real work:

```
{"question": "...", "answer": "B"}
```

- Models: `ollama/NAME` for local ones, `NAME@https://host/v1` for any service that speaks the OpenAI format (key in `MODEL_API_KEY`), or `claude-...` (`pip install anthropic`, then `ant auth login` or `ANTHROPIC_API_KEY`; [ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)).
- Checks: `exact`, `contains`, `number`, `choice`, or your own function: `--check mymodule:function`.
- `--drop 2|3|5|10` is the loss you accept, in points. `--cap` is the most questions to ask.
- `--price-now IN OUT --price-new IN OUT --monthly N` adds the money to the report.

Answers are saved, so a stopped run goes on without paying twice.

## How it stays honest

Every extra look at the results is another chance to be fooled by luck. So the test looks only at planned moments (50, 75, 110 questions and so on), and each look has a stricter limit than a single test would. This is an old idea from drug trials, called a group sequential test.

The textbook limits were wrong here. When two models rarely disagree, the usual formula trusts a spread that is too small, and in my first version up to 12% of the answers at the limit were wrong instead of 5%. Two changes fixed it: the spread has a floor that follows from your accepted loss, and `calibrate.py` tightens the limits until the worst case stays at or under 5% in all 20 settings.

## Limits

- It is only as good as your questions. They must look like your real work.
- "Right" must be checkable by code. It does not grade essays.
- The 5% promise holds for one comparison. If you try ten cheap models, one may pass by luck.
- I ran it with local models. The Claude and OpenAI-style routes are written from the documentation and tested with stand-ins, not with paid calls.
- Other tools stop model tests early too, for example [optstop](https://github.com/UKGovernmentBEIS/optstop) and [adaptive-eval](https://github.com/OfirArviv/adaptive-eval). They estimate a score or find the best model. This one answers a different question: is the cheap one good enough?

## Run the checks

```
python -m pytest -q
python calibrate.py                          # limits, about 20 seconds
python evaluate.py data/routerbench.pkl      # the table above, about 10 seconds
```

The example questions are US complaints filed with NHTSA, which are public domain.
