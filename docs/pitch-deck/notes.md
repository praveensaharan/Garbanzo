# Okaeri pitch deck: speaker notes

## 1. おかえり

Hi, I'm building Okaeri. A child comes home from school, and the first face they see is this chick on a tablet by the front door. It says おかえり, it remembers their day, and it keeps the parent in the loop without ever handing over the child's words. Everything you'll see is running live: Perxona for the face, ElevenLabs for the voice and the ears, a GPT model on Microsoft Foundry for the brain, and a child-safety model we fine-tuned ourselves.

## 2. 3:40 p.m. The key turns. Nobody is home.

Picture an eight-year-old at 3:40 on a weekday. She lets herself in, and the flat is quiet. In Japan there's even a word for these children: kagikko, the key kids. Two people have needs in that hour. The child wants someone to say okaeri and to listen while the day is fresh. The parent wants to know two things: did she get home, and is anything wrong. The tools today are a text message or a camera you watch from work. Neither is a welcome, and a camera is surveillance. Okaeri sits in that hour.

## 3. Live: one afternoon in five beats

Demo script, about three and a half minutes. Before you start: restart the server with a fresh database and OKAERI_GUARD_KEEPWARM=1, open the tablet page on the laptop and the parent page on your phone, press Start, wait for Avatar ready, then press Watch the door and step out of the camera's view. Beat 1: walk into view. The chick speaks first: おかえり, ハナ, Mom says you can have the pudding, how did the quarrel with Kenta end? Say: no button, no face recognition, the camera is off again. Beat 2: press Talk and say カエルの絵をかいたよ. Scribe listens, ElevenLabs speaks, code picks the face. Beat 3: press しゅくだい and hold the printed worksheet up to the camera, then とる (or Use the sample sheet). Six of nine, a hint for 23 minus 9, and the phone shows the score. Beat 4: say おされた. The face turns caring, it says it will tell Mom, and the phone buzzes: category and time, no words. Beat 5: press Parent arrives and read the summary aloud.

## 4. Three moments, three real screens

If the live demo fails, these are the same three moments captured from the running app. Left: the tablet greeting. It used the parent's relay note and the open thread from memory. Middle: the alert card on the parent's phone. It's built by a function that never receives the child's words, so it can't leak them. Right: the pickup summary. The model writes it, but code checks every time it mentions against the day's log, and if one doesn't match, a code-written summary is used instead.

## 5. It speaks first, without knowing faces

The organisers reward companions where the avatar is the point, so Okaeri now speaks first. The parent taps Watch the door once, which is also what lets the tablet play sound. When the child walks in, the chick greets them by name before they touch anything. How it sees is the important part: it never recognises faces. Five times a second it compares a tiny 64 by 48 grey copy of the frame with the last one, in memory, and counts how many pixels changed, after taking out the overall brightness so a light switching on isn't a person. Nothing is stored or sent, and the camera turns off as soon as someone is seen. Code then decides: a second door arrival within thirty minutes is ignored, so walking past the tablet again doesn't restart the afternoon.

## 6. Homework: code does the marking

Homework is where a chatbot would be dangerous: language models get sums wrong, and a companion that teaches a child a wrong answer is worse than none. So the model's job is only to read. Hana holds the worksheet up to the camera. The Foundry model transcribes each problem and what Hana wrote, in about four seconds, and solves nothing. Then code takes over. A small parser works out every answer exactly, including remainders for division, and marks each one. If it can't read an answer, it never marks it wrong. Code also writes the hint, here: take 10 from 23 and add 1. The model only writes the sentence of praise, and it never sees an answer, so it can't give one away; code checks that too. Mom's phone gets the score and the two sums to practise. We checked every problem with numbers up to 99 and all four operations: no hint ever states the answer.

## 7. Will I read what my child says? No.

This is the question every parent asks first, and the answer is no. On the left is what Hana said and what the chick said back. It never promises to keep a secret and it never asks permission: it says it will tell Mom. On the right is everything Mom gets: a category, a time, and a call button. That's a design rule enforced in code, not a setting. The function that builds alerts takes the flag and the time as inputs. It never receives the transcript, so there is nothing to leak. The day's conversation lives in memory for the last twelve exchanges and is never written to disk.

## 8. The model proposes. Code decides.

Here's the whole turn. The child's voice goes to ElevenLabs Scribe. Before any model sees the text, rules in code look for red flags in Japanese and English. If it's urgent, like a stranger at the door or smoke, the model is skipped entirely: a fixed reply and an alert. Otherwise the Foundry GPT model proposes a reply, an emotion and memory updates as strict JSON. Then code checks it: the reply can't promise secrecy, the face is picked from an allow-list of thirteen emotions, and only allowed kinds of memory are kept. Then our own model, Llama-Garvit, reads the reply as a second key. Only then does ElevenLabs speak it through the Perxona chick. Any model could sit in the brain box, because the decisions that matter are made in code.

## 9. Our own model reads every reply

This is the part we added this week: our own fine-tuned model in the loop. Llama-Garvit is a LoRA on Meta's Llama Guard 3 1B, trained for content aimed at children four to twelve. On its 727 held-out lines it catches 99.6 percent of unsafe lines, against 51.9 for the base model, with 0.6 percent false alarms. We also measured it inside Okaeri on 24 labelled lines. Read in Japanese it caught 8 of 12, because it was trained on English. So the brain writes an English gloss of every reply, the guard reads the gloss, and it caught all 12. The cost is false alarms on lines written to sit right at the edge: 4 of 12. That's the trade we chose, because a held-back reply just becomes a gentle "tell me more". It's a second key, never the only one: it can't send an alert, and if Modal is cold or down, the reply goes through on the code checks alone.

## 10. Each service does one job

Each service has exactly one job, behind one adapter in the code, so any of them can fail without taking the others down. Perxona is the face: the chick has sixty motions, and the emotion it shows is chosen by code from the thirteen it supports, so a worried child never gets a giggle. ElevenLabs is the voice and the ears. We picked the Jessica voice by generating the same lines with several voices and comparing them, and Scribe transcribes a seven-second clip in about 1.3 seconds. The brain is gpt5mini on Microsoft Foundry with a strict JSON schema. Our guard runs on a single L4 on Modal. If ElevenLabs is out of budget, the chick speaks with Perxona's own voice; if Scribe fails, the browser listens; if the brain fails, a fixed line keeps the turn safe.

## 11. Promises, kept in code

A product for children has to be strict about what it won't do, so these are rules in code, each with a test. It never shows the transcript. It never promises secrecy. It never recognises faces. It never speaks in a parent's voice: a parent's voice note plays as their own recording. And it has a daily limit, after which it tells the child to go and play outside. It never gives away a homework answer. On the right is how we hold ourselves to it: 109 tests, including property tests that generate random inputs to check, for example, that a flag never disappears and that alerts never depend on what was said. Every paid call is rate-limited, capped per day and metered, so a stuck loop can't burn the credits.

## 12. Next: more of the afternoon

Where this goes next is more of the afternoon, each built the same way: the model proposes, code decides. Okaeri could read the school letter and make tomorrow's checklist, with code keeping the dates. Story time, in the chick's voice. And our own guard should learn Japanese, so it reads the child's language directly instead of an English gloss. Thank you. Come and walk past the tablet after the talks: the chick will say おかえり.
