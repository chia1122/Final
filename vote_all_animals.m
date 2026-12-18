% One vote per original WAV. Skip the nested shortlist copies.
base = fileparts(mfilename('fullpath'));
root = fullfile(base,'ASAS_Final_Project_SoundFile');
files = dir(fullfile(root,'*','*.wav'));
paths = fullfile(string({files.folder}),string({files.name}));
assert(~isempty(paths))
out = fullfile(base,'all-votes');
[T,G] = predict_animal_synthesis(paths,out,8,4);
assert(height(T)==numel(paths))
G.ClearAdditive = zeros(height(G),1);
G.ClearSubtractive = G.ClearAdditive;
for i=1:height(G)
    ok = T.Group==G.Group(i) & T.Evidence=="One meets threshold";
    G.ClearAdditive(i)=sum(ok & T.Prediction=="Additive");
    G.ClearSubtractive(i)=sum(ok & T.Prediction=="Subtractive");
end
writetable(G,fullfile(out,'groups.csv'));
