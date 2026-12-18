ASAS Homework 6: Sine + Noise (S+N) Decomposition and Resynthesis

Prof. Yi-Wen Liu

Dec. 2, 2026

Guidelines

Due  on  Friday  Dec.  18,  2026  at  23:59

1.  Please refer to Lecture 7 for the background and description of methods.

2.  The programming resources are the <*.m> files given to you in HW4 and HW5.

Please  integrate  the  codes  and  implement  S+N  decomposition  and  the  noise

resynthesis method described in Lec. 7.

3.  Be aware of the bug fix in sinusoidal synthesis. Replace < <AdditiveSynth2026.m>

with <AdditiveSynth2026_HsuSM.m>.

Required activities

l  Evaluation of sound quality in terms Subjective Difference Grade (SDG).

l

Systematically  vary  at  least  one  of  the  following  parameters:  frame  rate,

maximum number of sinusoidal tracks, and the order of linear prediction.

Optional activities

l  Evaluate the naturalness of time stretching (both the S and the N part). Possibly

comparing the listening test with the results of only stretching the S part.

l  Evaluate the naturalness of pitch shifting. Note that the N part does not need to

shift, in my opinion.

1

Report format suggestions:

1.  The page limit = 4 (plus one additional page for references). Please use single-

column  and  1.5x  spacing  between  lines,  so  that  the  Professor  can  insert

comments more conveniently when reading your report.

2.  Please

include  the

following  sections:

Introduction,  Methods,  Results,

Discussions, and References.

A.  In the Introduction Section, you may do a survey on the traditional vocoders

that are based on sine + noise decomposition or similar ideas.

B.  In the Methods Section, describe your signal processing algorithm thoroughly,

using equations and/or pseudocodes. Then, you may describe how you (and

partners) systematically vary the parameters and evaluate the sound quality of

resynthesis.

C.  In the Results Section, please describe the sound files that you use and report

the sound quality in subjective difference grades (SDGs). You may also include

objective sound quality tools for comparison; for this, please give full citation

to your tools.

D.  In  the  Discussion  Section,  talk  about  any  interesting  things  you  and  group

members find, and point out directions for further investigation.

E.  In  the  Reference  Section,  please  start  to  adhere  to  the  IEEE  or  APA  format.

More information: https://pitt.libguides.com/citationhelp/overview

Please name your PDF file as <ASAS_HW6_[your name].pdf> and separately upload

them. You may put all other files in one single .zip.

2

