use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use Choose63 qw(family kind choose hit arms);
use AtlasTables qw(rows index_by);

my (@rows,@training,%seen,%manifests);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst)) {
    my $base="whole/results/prefix56/$w";
    my $audit=index_by("whole/results/$w/all-audit.csv",'issue');
    my $proof=index_by("$base-proofs.csv",'issue');
    my $historical=$w ne 'twentieth' && $w ne 'twentyfirst';
    for my $r (rows("$base-reports.csv")) {
        my $k=$r->{issue};
        my $a=$audit->{$k} or die "missing $k";
        my $p=delete $proof->{$k} or die "duplicate or missing proof $k";
        die "join $k" unless !$seen{$k}++ && $r->{wave} eq $w && $p->{wave} eq $w
            && $r->{repo} eq $a->{repo} && $p->{methods} eq $a->{declarations}
            && $p->{pool} eq $a->{pool} && $r->{labels} eq $a->{mapped};
        for my $arm (keys %$p) {
            next if $arm =~ /^(wave|issue|pool|methods)$/;
            die "digest $k $arm" unless $p->{$arm}=~/^[0-9a-f]{64}$/;
            next if $arm eq 'depths';
            die "rank $k $arm" unless $r->{$arm}=~/^\d+$/ && $r->{$arm}<=$a->{pool}
                && ($r->{$arm}>0)==($r->{labels}>0);
        }
        die "missing arm $k" if grep {!exists $p->{$_}} arms(),$w ne 'twentyfirst' ? qw(common common5) : ();
        $r->{family}=family($r->{repo});
        die "leak $k" unless ($manifests{$a->{manifest}}//=$r->{family}) eq $r->{family};
        $r->{kind}=kind(@$a{qw(logs frameCalls)});
        $r->{proof}=$p;
        $r->{cohort}=$historical ? 'earlier' : 'later';
        push @rows,$r;
        push @training,$r if $historical && $r->{difficult};
    }
    die "proofs $w" if keys %$proof;
}
die 'denominator' unless @training==145 && @rows==445;
my @cols=(qw(wave issue repo family cohort separate difficult labels kind),arms(),
          qw(any8 any10),map {my $x=$_;map {$x.$_} qw(Arm Floor Reports Families Rank Digest)} qw(group global));
print join(',',@cols),"\n";
for my $r (@rows) {
    for my $mode (qw(group global)) {
        my ($arm,$floor,$n,$families)=choose(\@training,$r->{family},$mode eq 'group' ? $r->{kind} : 'all');
        @$r{map {$mode.$_} qw(Arm Floor Reports Families Rank Digest)}
            =($arm,$floor,$n,$families,$r->{$arm},$r->{proof}->{$arm});
    }
    $r->{any8}=0+!!grep {hit($r->{$_})} arms();
    $r->{any10}=exists $r->{common} ? 0+($r->{any8} || hit($r->{common}) || hit($r->{common5})) : '';
    print join(',',@$r{@cols}),"\n";
}
