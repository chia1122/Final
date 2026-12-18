function listen_sweep(id, models, dataDir)
% LISTEN_SWEEP  Replay labelled 3 s optimization examples. Not a blind test.
%   listen_sweep('B01',["REF","A2","A5","A10","A20"])
%   listen_sweep('M03',["REF","N8","N16","N24","N32"],'../rerun')
if nargin<1, id="B01"; end
if nargin<2, models=["REF","A5","N24"]; end
if nargin<3, dataDir=fileparts(fileparts(mfilename('fullpath'))); end
T=readtable(fullfile(dataDir,'sweep.csv'),'TextType','string');
id=string(id);
models=reshape(string(models),1,[]);
assert(isscalar(id) && ismember(id,T.id),'Unknown clip ID.');
for model=models
    row=T(T.id==id & T.model==model,:);
    assert(height(row)==1 && ~isempty(regexp(char(id+"_"+model),'^[A-Z0-9_]+$','once')), ...
        'Unknown clip/model pair: %s %s',id,model);
    [x,fs]=audioread(fullfile(dataDir,'audio',id+"_"+model+".wav"));
    assert(fs==44100 && isequal(size(x),[132300 1]) && max(abs(x))<=0.9,'Unexpected audio.');
    fprintf('%s  %s  %s   LSD %.2f dB   SC %.3f\n',id,row.animal,model,row.lsd_db,row.sc);
    % Reduce all levels by the same amount. Do not peak-normalize each file.
    player=audioplayer(0.5*x,fs);
    playblocking(player);
    pause(0.4);
end
end
