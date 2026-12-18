function outDir = analyze_sweep(dataDir)
% ANALYZE_SWEEP  Verify the ASAS 3 s WAVs, then compare paired parameter changes.
%   outDir = analyze_sweep()              % bundled sweep
%   outDir = analyze_sweep('../rerun')    % new sweep.py output
% Base MATLAB R2021a+. No Signal Processing Toolbox is needed.
here = fileparts(mfilename('fullpath'));
if nargin < 1, dataDir = fileparts(here); end
T = readtable(fullfile(dataDir,'sweep.csv'),'TextType','string');
T = sortrows(T,{'id','family','param'});
groups = ["birds","rhythmic","mammals"];
methods = ["additive","subtractive"];
ids = unique(T.id);
assert(numel(ids)==12 && isequal(sort(unique(T.group)),sort(groups(:))), ...
    'Expected 12 clips in birds, rhythmic and mammals.');
models = sort(unique(T.model));
assert(any(models=="REF") && all(ismember(methods,T.family)), ...
    'Expected reference, additive and subtractive rows.');
for g=groups
    assert(numel(unique(T.id(T.group==g)))==4,'Expected four clips per group.');
end

% Reproduce sweep.py from the distributed PCM files, including quantization.
T.lsd_check = nan(height(T),1);
T.sc_check = nan(height(T),1);
T.delta_lsd = nan(height(T),1);
T.delta_sc = nan(height(T),1);
T.previous_model = repmat("",height(T),1);
for i=1:numel(ids)
    clip = T.id==ids(i);
    assert(isequal(sort(T.model(clip)),models) && numel(unique(T.group(clip)))==1, ...
        'Missing or duplicate model, or inconsistent group in %s.',ids(i));
    ref = find(clip & T.model=="REF");
    assert(all(abs(T.rms_dbfs(clip)-T.rms_dbfs(ref))<0.01),'Gain mismatch in %s.',ids(i));
    [X,mask] = powerFrames(dataDir,T(ref,:));
    floorPower = max(X,[],1)*1e-7;
    assert(all(T.active(clip)==nnz(mask)),'Active frame mismatch in %s.',ids(i));
    for r=find(clip).'
        if r==ref
            Y=X;
        else
            Y=powerFrames(dataDir,T(r,:),mask);
        end
        delta = 10*log10(max(Y,floorPower)./max(X,floorPower));
        T.lsd_check(r)=mean(sqrt(mean(delta.^2,1)));
        T.sc_check(r)=norm(sqrt(Y)-sqrt(X),'fro')/norm(sqrt(X),'fro');
        assert(abs(T.lsd_check(r)-T.lsd_db(r)) < 1e-6 && ...
               abs(T.sc_check(r)-T.sc(r)) < 1e-6, ...
            'Waveform and table metrics disagree for %s.',T.wav(r));
    end
    for f=methods
        rows = find(clip & T.family==f);
        assert(all(diff(T.param(rows))>0),'Invalid parameter sequence.');
        T.previous_model(rows(2:end))=T.model(rows(1:end-1));
        T.delta_lsd(rows(2:end))=diff(T.lsd_db(rows));
        T.delta_sc(rows(2:end))=diff(T.sc(rows));
    end
end

% Aggregate *within-clip differences*. The first setting has no predecessor.
S = T(T.id==ids(1) & T.model~="REF", ...
    {'group','family','model','param','cost','previous_model'});
perGroup=height(S);
S=repmat(S,numel(groups),1);
S.group=repelem(groups(:),perGroup);
fields={'n_clips','mean_lsd_db','mean_sc','mean_delta_lsd_db','mean_delta_sc', ...
    'n_lower_lsd','n_lower_sc'};
for k=1:numel(fields), S.(fields{k})=nan(height(S),1); end
for k=1:height(S)
    j=T.group==S.group(k) & T.model==S.model(k);
    S.n_clips(k)=nnz(j);
    S.mean_lsd_db(k)=mean(T.lsd_db(j));
    S.mean_sc(k)=mean(T.sc(j));
    if S.previous_model(k)~=""
        S.mean_delta_lsd_db(k)=mean(T.delta_lsd(j));
        S.mean_delta_sc(k)=mean(T.delta_sc(j));
        S.n_lower_lsd(k)=nnz(T.delta_lsd(j)<0);
        S.n_lower_sc(k)=nnz(T.delta_sc(j)<0);
    end
end
% Create a fresh result folder. Never overwrite the input or an older run.
outDir=tempname(here);
[ok,msg]=mkdir(outDir);
assert(ok,'Output folder creation failed: %s',msg);
writetable(T,fullfile(outDir,'per_clip.csv'));
writetable(S,fullfile(outDir,'by_group.csv'));
fprintf('Verified %d WAVs across %d clips. Results: %s\n',height(T),numel(ids),outDir);
plotGroups(S,groups,methods,fullfile(outDir,'sensitivity.png'));
end

function [P,keep]=powerFrames(folder,R,keep)
expected="audio/"+R.id+"_"+R.model+".wav";
assert(R.wav==expected && ~isempty(regexp(char(R.id+"_"+R.model),'^[A-Z0-9_]+$','once')), ...
    'Unexpected clip or model name.');
file=fullfile(folder,'audio',R.id+"_"+R.model+".wav");
info=audioinfo(file);
assert(info.NumChannels==1 && info.SampleRate==44100 && info.BitsPerSample==16 ...
    && info.TotalSamples==3*44100,'Unexpected WAV format: %s',file);
y=audioread(file);
assert(max(abs(y))<=0.9 && abs(max(abs(y))-R.peak)<1e-7 && ...
    abs(10*log10(mean(y.^2))-R.rms_dbfs)<1e-6,'Level mismatch: %s',file);
n=2048;
z=y((1:n).'+(0:512:numel(y)-n));
z=z-mean(z,1);
if nargin<3
    e=mean(z.^2,1);
    keep=e>=1e-3*max(e);
end
w=0.5-0.5*cos(2*pi*(0:n-1)'/(n-1));
F=fft(z(:,keep).*w,n,1);
bins=ceil(80*n/44100):floor(10000*n/44100);
P=abs(F(bins+1,:)).^2;
end

function plotGroups(S,groups,methods,file)
palette=[0.03 0.43 0.41; 0.76 0.34 0.09; 0.21 0.34 0.69];
labels={'Birds','Rhythmic calls','Mammals'};
heads={'Additive synthesis','Noise-driven LPC'};
xlabels={'Sinusoids per frame (K)','Filter order (p)'};
metrics={'mean_lsd_db','mean_sc'};
ylabels={'LSD (dB)','Spectral convergence'};
fig=figure('Visible','off','Color','w','Position',[40 40 1280 800]);
cleanup=onCleanup(@()close(fig)); %#ok<NASGU>
layout=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');
title(layout,'Reconstruction error by synthesis parameter', ...
    'FontSize',20,'FontWeight','bold','Color',[0.11 0.2 0.33]);
subtitle(layout,'Mean of four 3 s examples per group   /   Lower values indicate closer spectra', ...
    'FontSize',12,'Color',[0.3 0.39 0.5]);
for m=1:2
    for f=1:2
        ax=nexttile(layout);
        hold(ax,'on');
        grid(ax,'on');
        ax.Color='w'; ax.FontSize=11; ax.XColor=[.15 .22 .32]; ax.YColor=ax.XColor;
        styles={'-o','--s','-.^'};
        for g=1:3
            idx=S.group==groups(g) & S.family==methods(f);
            x=S.param(idx); y=S.(metrics{m})(idx);
            plot(ax,x,y,styles{g},'Color',palette(g,:),'MarkerFaceColor','w', ...
                'LineWidth',2,'MarkerSize',7,'DisplayName',labels{g});
        end
        xticks(ax,x); pad=max(0.5,0.05*(max(x)-min(x)));
        xlim(ax,[min(x)-pad max(x)+pad]);
        ylim(ax,[0 max(0.01,1.12*max(S.(metrics{m})))]);
        if m==1, title(ax,heads{f},'Color',[.11 .2 .33]); end
        xlabel(ax,xlabels{f}); ylabel(ax,ylabels{m});
        if m==1 && f==1
            lg=legend(ax,'Orientation','horizontal','Box','off','TextColor',[.11 .2 .33]);
            lg.Layout.Tile='south';
        end
    end
end
exportgraphics(layout,file,'Resolution',180,'BackgroundColor','white');
end
