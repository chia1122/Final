% Recompute votes from the original per-recording features, without overwriting them.
base=fileparts(mfilename('fullpath'));
T=readtable(fullfile(base,'all-votes','recordings.csv'),'TextType','string');
M=T.M90; E=T.LPC_Error_dB;
[id,group]=findgroups(T.Group);
n=accumarray(id,1); weights=1./n(id);
limits=[8 4; median(M) median(E); weightedMedian(M,weights) weightedMedian(E,weights)];
out=fullfile(base,'median-votes');
if ~isfolder(out), mkdir(out); end
G=table(group,n);
for j=1:3
    m=limits(j,1); e=limits(j,2);
    a=M/m<=E/e;
    ambiguous=(M<=m)==(E<=e);
    fprintf('%.9f %.9f A=%d S=%d ambiguous=%d changed=%d\n',m,e,sum(a),sum(~a),sum(ambiguous),sum(a~=(T.Prediction=="Additive")));
    names={'OriginalA','MedianA','BalancedA'};
    G.(names{j})=accumarray(id,double(a));
    if j==2
        R=T; R.M_limit(:)=m; R.Error_limit_dB(:)=e;
        R.Prediction(:)="Subtractive"; R.Prediction(a)="Additive";
        R.Evidence(:)="One meets threshold";
        R.Evidence(ambiguous & M<=m)="Both plausible";
        R.Evidence(ambiguous & M>m)="Neither strong";
        G.MedianS=n-G.MedianA;
        G.Ambiguous=accumarray(id,double(ambiguous));
        writetable(R,fullfile(out,'recordings.csv'));
    end
end
disp(G); writetable(G,fullfile(out,'groups.csv'));
writetable(array2table(limits,'VariableNames',{'M90','Error_dB'},'RowNames',{'Original','Median','Balanced'}),fullfile(out,'limits.csv'),'WriteRowNames',true);
function v=weightedMedian(x,w)
[x,i]=sort(x);
v=x(find(cumsum(w(i))>=sum(w)/2-1e-10,1));
end
