use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by rows);
use Digest::SHA;
my ($w)=@ARGV;
die "expected peer input directory\n" unless @ARGV==1;
my %digests=(
    deep=>'c6642e76c4bc3efbe14cf6b966a64bcdaa7a5bb8536673addde513ca3b26edfb',
    quality=>'e60a9c129ddd7e41da05ffca324a6d9e1af97694658d94c199236cd80b95191a',
    excluded=>'6fc33e38272da8d33722aa967457a2e71b0b866d8b39845050cdfdbdd43c07fd',
    reserve=>'45465ef8836b012ed04716b0f603d5e2005638a0348b3ad5499593704aeaa1af'
);
my %parts;
for my $name (sort keys %digests) {
    my $path="$w/atlas-$name-39.csv";
    open my $h,'<:raw',$path or die "$path $!";
    die "modified $path\n" unless Digest::SHA->new(256)->addfile($h)->hexdigest eq $digests{$name};
    close $h or die $!;
    $parts{$name}=index_by($path,'issue');
}
my $hard=index_by("$w/peer-hard-audit.csv",'issue');
my $book=index_by("$w/casebook-peer.txt",'issue');
my $next=index_by('results/next-pairs.csv','issue');
my %atlas;
for my $wave (qw(external reserve next fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth nineteenth-legacy twentieth)) {
    for my $r (rows("results/$wave-pairs.csv")) {
        die "repeated link" if $atlas{$r->{issue}};
        $atlas{$r->{issue}}=$r;
    }
}
sub same {
    my ($k,$a,$b,@extra)=@_;
    die "$k missing" unless $a && $b;
    for my $col (qw(issue repo parent fix fields_sha256),@extra) {
        die "$k $col mismatch" unless $a->{$col} eq $b->{$col};
    }
}
my (%totals,%repos);
for my $set (qw(quality excluded reserve)) {
    for my $k (sort keys %{$parts{$set}}) {
        my $r=$parts{$set}{$k};
        my $h=delete $hard->{$k};
        same($k,$h,$r);
        my $group=$set;
        if ($set eq 'quality') {
            if ($r->{source} eq 'atlas_next') {
                same($k,$r,delete $next->{$k},'files');
                $group='next';
            } else {
                same($k,$r,delete $parts{deep}{$k},qw(files log_lines source sample issue_url fix_url));
                $group='deep';
            }
        }
        my $b=delete $book->{$k};
        die "$k casebook" unless $b ? ($b->{repo} eq $r->{repo} && $h->{section} eq 'scored') : $h->{section} ne 'scored';
        my $a=delete $atlas{$k};
        same($k,$r,$a,'files') if $a;
        my $name=join ',', $set,$group,$h->{section};
        my $out=$totals{$name}//=[0,0,0];
        $out->[0]++;
        $out->[1]++ if $b;
        $out->[2]++ if $a;
        $repos{$name}{$r->{repo}}=1;
    }
}
die 'unmatched rows' if keys %$hard || keys %$book || keys %$next || keys %{$parts{deep}};
print "catalogue,component,section,rows,casebook,linked,repos\n";
for my $name (sort keys %totals) {
    print join(',',$name,@{$totals{$name}},scalar keys %{$repos{$name}}),"\n";
}
