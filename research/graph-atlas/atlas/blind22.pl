use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);

open my $h,'<:raw','whole/blind21.py' or die $!;
local $/;
my $src=<$h>;
close $h or die $!;
die 'source scorer' unless sha256_hex($src) eq 'ce341ed28e80e184c49f1642df44e17c8f03ba185fc47dcf43bacf5e5f1f8704';
sub change {
    my ($from,$to,$n)=@_;
    die $from unless ($src=~s/\Q$from\E/$to/g)==($n//1);
}
change('Issue seven full orders for intake 21.','Issue seven full orders for intake 22.');
change('twentyfirst','twentysecond',3);
change('atlas.sources21','atlas.sources22');
change('from atlas.state_links import ARMS, combine','from atlas.symptoms22 import ARMS, predict');
change(q{    extra,typed,credit,pairs,invalid=combine(rows,files,record["logs"],choice.worst(registered),depth)
    scores.update(extra)
    stats=(int(typed.sum()),int((credit>0).sum()),int(pairs.sum()),invalid,digest(credit.astype("<i8").tobytes()))},
q{    extra,stats=predict(rows,files,record,choice.worst(scores["distant"]),depth.shape[1])
    scores.update(extra)});
change('typed=support[0],writers=support[1],witnesses=support[2]',
       'triggers=support[0],marked=support[1],scanned=support[2]');
print $src;
