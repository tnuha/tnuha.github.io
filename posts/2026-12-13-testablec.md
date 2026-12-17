# Refactoring sucks but your code needs audited

I think a lot of us have seen that normal distribution wojak meme
with an amateur on one end, an esoteric philosopher on the other,
and the average case in the middle, and both ends
agree that some stupid way about something is actually
the best way.
This blog is one part the previous point applied to firmware rehosting,
another part relating to John Regehr's post on
[writing fuzzable code](<https://blog.regehr.org/archives/1687>),
and another part a discussion of a new method we used
to find a few bugs in littlefs.

Essentially, somewhat selfishly,
I subjected myself and my senioritis friends to a very
painfully naive approach towards firmware rehosting
for the sake of dynamic analysis in my advisor's
CPS/IoT security class.
This was selfish in that I've been working on research
in this particular direction and wanted to experience
first hand how "bad" it could get.
Frankly I owe these guys for going through with this
instead of something more fun like an RF spoofing attack.

The approach was to meet the C and C++ people where they were
in the claim that their language is "just" portable assembly;
any logic that works for a particular thing *should* Just Work™
for anything that a compiler for their language targets.
And I mean, yeah, for the most part this applies.
the "module system", if you can call a pile of header files that,
for these languages should make it easy for an individual source file
that doesn't have special hardware interfacing logic
should "just" cleanly translate to another host architecture.
That is, until the Rot hits your codebase
and every rule of "separation of concerns" and "clean code"
and everything else goes out the window.
This is ultimately the root of the firmware rehosting space,
which includes some classics like [HALucinator](<https://www.usenix.org/conference/usenixsecurity20/presentation/clements>),
and a recent personal favorite, the [Penguin](<https://github.com/rehosting/penguin>) rehoster.
Each of these approximate hardware access as far as system coherency is concerned,
but typically assumes that a naive rehosting approach is invalid.

### And thus, the bell curve

We set the stage with a handful of firmware modules from
[ardupilot](<https://ardupilot.org/>):
[littlefs](<https://github.com/littlefs-project/littlefs>),
[AP_GPS_NMEA](<https://github.com/ArduPilot/ardupilot/blob/master/libraries/AP_GPS/AP_GPS_NMEA.cpp>),
and [AP_JSON](<https://github.com/ArduPilot/ardupilot/tree/master/libraries/AP_JSON>).
AP_GPS_NMEA relies heavily on specialized nautical hardware,
but has its own [data specification underlying the GPS system](<https://en.wikipedia.org/wiki/NMEA_0183>),
so our testing largely honed in on this.

Folks in the programming language implementation space are likely aware
of how common it is for a home-grown parser breaking,
so they might intuit that these last two systems would be ripe for the picking.
These actually ended up being the most robust.

Ardupilot is, as a lot of C++ codebases are,
a kind of tangled web of inheritance between classes.
If class `B` inherits from class `A`,
you sure as hell can't instantiate a `B` if you can't instantiate an `A`,
no matter *what* you're trying to do with that class.
Ardupilot basically tells you
"Some logic that should otherwise be stateless is tied to some abstract peripheral?
Don't even think about invoking that logic without figuring out how to perform
that instantiation. And no, I'm not going to use it even if you can figure it out."

So, a cheap way around this is to spend a non-negligible amount of time forking the project,
discovering which dependencies actually matter and which don't, and
following through on the usual harnessing song and dance.
So, don't get me wrong: this is still fuzzing applied to a large codebase worked on
by hobbyists, engineers in the American defense industry, academics, etc.
Pains in harnessing this project are paramount.
But I think the following line count for the diff we developed to
[harness the GPS NMEA module](<https://github.com/tnuha/AP_GPS_Fuzzer>)
accompanied by [the harness code itself](<https://github.com/tnuha/AP_GPS_Fuzzer/blob/main/harness.cpp>)
should say *something* about how much architecture at large can really hurt or help
when auditing a project.

```bash
❯ wc -l ardupilot.patch 
7153 ardupilot.patch
```

```c++
extern "C" int LLVMFuzzerTestOneInput(uint8_t *data, size_t len) {
  auto gps = AP_GPS();
  auto params = AP_GPS::Params();

  Fuzz::UARTDriver uart(0);
  AP_GPS::GPS_State state{};
  AP_GPS_NMEA nmea(gps, params, state, &uart);

  for (size_t i = 0; i < len; i++)
    nmea._decode(data[i]);

  return 0;
}
```

AP_JSON has similar results as we found
[here](<https://github.com/Gwalker1313/ardupilot-fuzzers/tree/main/ap-json-fuzzer>).

In contrast, a module with likely more eyes on it than ardupilot's nautical GPS system,
littlefs, is literally just two C source files.
Its entire interface fits into a 790 line header file, counting whitespace,
comments, etc. The filesystem can be given a single memory region and go on with its life.
Surely, we thought, this codebase is small enough to where
our fuzzing efforts will largely be a waste of time.
Maybe someone formally verified it, or OSSFuzz has it covered, something to this effect.

We found two bugs. Both of which by intentionally mutating bytes already in storage,
which we believe to be reasonable within the context of microcontrollers.

### Bug one

Bugtracker link [here](<https://github.com/littlefs-project/littlefs/issues/1254>),
but essentially we have another case of a use-after-free sort of bug where
global state still indicates that a move is pending, despite global state up the chain
being invalid to permit this sort of action.

Personally, if I revisit this project, this would be one I'd like to see be turned into a
proof of concept as a vulnerability.

### Bug two

Bugtracker link [here](<https://github.com/littlefs-project/littlefs/issues/1255>).
Ironically, some logic surrounding orphaning a commit results in data recovery.

Like the previous bug, this is kind of an approximation of a voltage attack while data is in transit,
or something getting corrupted in persistent storage before control is returned to lfs's logic.
Data recovery after a semantically valid deletion is always a scary consequence.

## Stupid direct targets can be more fruitful!

So, what did we learn? More or less, firmware rehosting is a large space
obviously because of limitations like this where dependent hardware has critical implications on the system,
but in seemingly small and self-contained pieces, this can *still* manifest as a blocker.
Your sweet json parser optimized for your specific in-house ASIC may be written in C,
but if it depends on some I/O configuration, it'll need some refactoring before it can be tested!

On the flip side, I get the impression that littlefs hasn't been externally audited like this
largely because of the implicit hardware dependency. This is a storage module, after all,
and as everyone knows storage needs, well, hardware storage.
But your average workstation will sometimes have the requisite peripherals to conduct these
sorts of experiments without performing a full, state-of-the-art, QEMU-driven
firmware rehosting to analyze your module's logic.

