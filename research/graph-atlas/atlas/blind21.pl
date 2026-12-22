use strict;
use warnings FATAL => 'all';

my $file='whole/blind20.py';
open my $h,'<:raw',$file or die $!;
local $/;
my $src=<$h>;
close $h or die $!;
sub change {
    my ($from,$to,$n)=@_;
    die $from unless ($src=~s/\Q$from\E/$to/g)==($n//1);
}
change('Issue only registered and distant receipts.','Issue seven full orders for intake 21.');
change('twentieth','twentyfirst',4);
change('from atlas.twentyfirst_policy import apply',"from atlas.twentieth_policy import apply\nfrom atlas.state_links import ARMS, combine");
change('ORDERS=("registered","distant")','ORDERS=("registered","distant",*ARMS)');
change('from atlas.sources20 import sources','from atlas.sources21 import sources');
change('len(pins)==39 and len(streams)==78','len(pins)>0 and len(streams)==2*len(pins)');
change('len(receipts)==78','len(receipts)==len(pins)*len(ORDERS)');
change('files=sources(pin) if any(expanded(record)) else {}','files=sources(pin)');
change('    assert tuple(scores)==ORDERS',q{    extra,typed,credit,pairs,invalid=combine(rows,files,record["logs"],choice.worst(registered),depth)
    scores.update(extra)
    stats=(int(typed.sum()),int((credit>0).sum()),int(pairs.sum()),invalid,digest(credit.astype("<i8").tobytes()))
    assert tuple(scores)==ORDERS});
change('return scores,ranks,int(priority.sum())','return scores,ranks,int(priority.sum()),stats');
change('scores,ranks,count=rank(','scores,ranks,count,support=rank(');
change('priority=count,stream=rawhash,',q{priority=count,stream=rawhash,
                    typed=support[0],writers=support[1],witnesses=support[2],invalid=support[3],support=support[4],});
print $src;
