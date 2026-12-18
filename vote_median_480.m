% Recompute from the 12 original folders, excluding nested shortlist copies.
base=fileparts(mfilename('fullpath'));
files=dir(fullfile(base,'ASAS_Final_Project_SoundFile','*','*.wav'));
paths=fullfile(string({files.folder}),string({files.name}));
assert(numel(paths)==480 && numel(unique(string({files.name})))==480)
out=fullfile(base,'median-480');
[T,~]=predict_animal_synthesis(paths,fullfile(out,'baseline'),8,4);
assert(height(T)==480 && all(isfinite(T.M90+T.LPC_Error_dB)))
M=T.M90; E=T.LPC_Error_dB;
m=median(M); e=median(E);
T.M_limit(:)=m; T.Error_limit_dB(:)=e;
T.ScoreA=M/m; T.ScoreS=E/e;
a=T.ScoreA<=T.ScoreS;
T.Prediction(:)="Subtractive"; T.Prediction(a)="Additive";
both=M<=m & E<=e; neither=M>m & E>e;
T.Evidence(:)="One meets threshold";
T.Evidence(both)="Both plausible"; T.Evidence(neither)="Neither strong";
[id,Group]=findgroups(T.Group);
count=@(x) accumarray(id,double(x));
N=count(true(size(a))); assert(numel(N)==12 && all(N==40))
Additive=count(a); Subtractive=N-Additive;
Majority=repmat("Tie",size(N));
Majority(Additive>Subtractive)="Additive"; Majority(Additive<Subtractive)="Subtractive";
G=table(Group,N,Additive,Subtractive,Majority);
G.MedianM90=splitapply(@median,M,id);
G.MedianError_dB=splitapply(@median,E,id);
G.Both=count(both); G.Neither=count(neither);
G.Ambiguous=G.Both+G.Neither;
G.ClearA=count(M<=m & E>e); G.ClearS=count(M>m & E<=e);
writetable(T,fullfile(out,'recordings.csv'));
writetable(G,fullfile(out,'groups.csv'));
writetable(table(m,e,'VariableNames',{'M90','Error_dB'}),fullfile(out,'limits.csv'));
disp(G)
