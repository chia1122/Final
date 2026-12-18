function [T,G] = predict_animal_synthesis(inputPath,outDir,mLimit,eLimit)
% Run without arguments to select files, or pass a file/folder (recursive WAV).
% Example: [T,G] = predict_animal_synthesis("calls","results",8,4);
% Thresholds are exploratory. Standard rate conversion requires resample.
T=table(); G=table();
if nargin<1
    [names,folder]=uigetfile('*.wav;*.flac;*.mp3;*.m4a','選取動物叫聲','MultiSelect','on');
    if isequal(names,0), return; end
    paths=fullfile(folder,string(names(:)')); 
    if ischar(names), paths=string(fullfile(folder,names)); end
elseif isscalar(string(inputPath)) && isfolder(inputPath)
    d=dir(fullfile(inputPath,'**','*.wav'));
    paths=fullfile(string({d.folder}),string({d.name}));
else
    paths=string(inputPath);
end
if isempty(paths), error('No WAV files found.'); end
if nargin<2, outDir=fullfile(pwd,'synthesis-results'); end
if nargin<3, mLimit=8; end
if nargin<4, eLimit=4; end
validateattributes(mLimit,{'numeric'},{'scalar','positive','finite'});
validateattributes(eLimit,{'numeric'},{'scalar','positive','finite'});
for i=1:numel(paths)
    path=paths(i);
    [folder,name,ext]=fileparts(path);
    [~,group]=fileparts(folder);
    if strlength(group)==0, group="ungrouped"; end
    try
        [x,fs]=audioread(path);
        if fs<20000, error('Sample rate below 20 kHz.'); end
        [~,channel]=max(var(x,0,1)); x=x(:,channel);
        if fs~=44100, x=resample(x,44100,fs); end
        [m,e]=measureCall(x);
        M=median(m); E=median(e);
        % Tie-break: smaller normalized cost. Neither cost is a probability.
        if M/mLimit<=E/eLimit, method="Additive"; else, method="Subtractive"; end
        if M<=mLimit && E<=eLimit, evidence="Both plausible";
        elseif M>mLimit && E>eLimit, evidence="Neither strong";
        else, evidence="One meets threshold"; end
        T=[T;table(group,name+ext,numel(m),M,E,method,evidence,mLimit,eLimit,path,...
            'VariableNames',{'Group','File','ActiveFrames','M90','LPC_Error_dB','Prediction','Evidence','M_limit','Error_limit_dB','Path'})]; %#ok<AGROW>
    catch err
        warning('%s: %s',path,err.message);
    end
end
if isempty(T), error('No valid recordings.'); end
for group=unique(T.Group)'
    rows=T(T.Group==group,:);
    a=sum(rows.Prediction=="Additive"); s=height(rows)-a;
    vote="Tie";
    if a>s, vote="Additive"; elseif s>a, vote="Subtractive"; end
    G=[G;table(group,median(rows.M90),median(rows.LPC_Error_dB),a,s,...
        sum(rows.Evidence~="One meets threshold"),vote,'VariableNames',...
        {'Group','MedianM90','MedianError_dB','Additive','Subtractive','Ambiguous','Majority'})]; %#ok<AGROW>
end
if ~isfolder(outDir), mkdir(outDir); end
writetable(T,fullfile(outDir,'recordings.csv'));
writetable(G,fullfile(outDir,'groups.csv'));
disp(T(:,1:7)); disp(G);
end

function [m,e]=measureCall(x)
N=2048; hop=512; order=24;
if length(x)<N, error('Recording shorter than one frame.'); end
starts=1:hop:length(x)-N+1;
energy=zeros(size(starts));
for j=1:numel(starts)
    energy(j)=var(x(starts(j)+(0:N-1)),1);
end
if max(energy)<=0, error('Silent or constant signal.'); end
starts=starts(energy>=max(energy)*1e-3);
w=0.5-0.5*cos(2*pi*(0:N-1)'/(N-1));
f=(0:N/2)'*44100/N; band=find(f>=80 & f<=10000);
m=zeros(size(starts)); e=m;
for j=1:numel(starts)
    y=x(starts(j)+(0:N-1)); y=(y-mean(y)).*w;
    P=abs(fft(y)).^2; P=P(1:N/2+1);
    b=P(band);
    if sum(b)==0, error('No energy in analysis band.'); end
    % Local peaks claim +/-2 bins once. Cover residual bins if necessary.
    k=find(b>=[-Inf;b(1:end-1)] & b>[b(2:end);-Inf]);
    [~,idx]=sort(b(k),'descend'); k=k(idx);
    target=0.9*sum(b); total=0; count=0; pos=1;
    while total<target
        if pos<=numel(k), c=k(pos); pos=pos+1;
        else, [~,c]=max(b); end
        if b(c)==0, continue; end
        bins=max(1,c-2):min(length(b),c+2);
        total=total+sum(b(bins)); b(bins)=0; count=count+1;
    end
    m(j)=count;
    % Autocorrelation LPC (Yule-Walker), with diagonal loading.
    r=real(ifft(abs(fft(y,2*N)).^2)); r=r(1:order+1)/r(1);
    r(1)=r(1)+1e-9;
    A=[1; -(toeplitz(r(1:order))\r(2:end))];
    H=1./abs(fft(A,N)).^2;
    % Same 11-bin power smoothing, -70 dB floor and gain alignment.
    ref=movmean(P,11); model=movmean(H(1:N/2+1),11);
    ref=ref(band); model=model(band);
    delta=10*log10(max(ref/max(ref),1e-7)./max(model/max(model),1e-7));
    e(j)=sqrt(mean((delta-mean(delta)).^2));
end
end

