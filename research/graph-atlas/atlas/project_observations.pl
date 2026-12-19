use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines);
use LogEvidence qw(evidence);
use Time::HiRes qw(sleep);
use JSON::PP;

my ($root,$pace) = @ARGV;
die "expected cache location\n" unless defined $root;
$pace //= 0;
die "expected nonnegative pause in milliseconds\n" unless $pace =~ /^\d+$/;
my (%cases,%want,%jira,%fields,@order);
sub read_table {
    my ($path,$fn)=@_;
    open my $h,'<',$path or die "$path $!";
    die "schema $path" unless <$h> =~ /^issue,/;
    while (<$h>) { chomp; $fn->(split /,/,$_,-1) }
    close $h or die $!;
}
for my $name (qw(project ninth)) {
    read_table("results/$name-census.csv",sub {
        my ($k,$repo,$wave,$parent)=@_;
        die $k if exists $cases{$k} || $k !~ /^([A-Z0-9]+)-\d+$/;
        $want{"$wave/jira/$1"}{$k}=1;
        $cases{$k}=[$repo,$wave,$parent];
        push @order,$k;
    });
}
for my $wave (qw(reserve next fourth fifth sixth seventh eighth ninth)) {
    read_table("results/$wave-pairs.csv",sub {
        my ($k,$repo,$sha,undef,undef,$count,$parent)=@_;
        return unless exists $cases{$k};
        die "pair $k" if exists $fields{$k} || "@{$cases{$k}}" ne "$repo $wave $parent";
        $fields{$k}=[$sha,$count];
    });
}
for my $dir (sort keys %want) {
    my $ids=encode_json($want{$dir});
    for my $p (sort glob("$root/$dir/*.json")) {
        open my $f,'-|','jq','-c','--argjson','ids',$ids,'.issues[] | select($ids[.key]) | [.key,.fields]', $p or die $!;
        while (<$f>) {
            my ($k,$r)=@{decode_json($_)};
            die "hash $k" unless !exists $jira{$k} && digest($r) eq $fields{$k}[0];
            my @e=evidence(log_lines($r->{description}));
            die "logs $k $e[0] vs $fields{$k}[1]" unless $e[0]==$fields{$k}[1];
            $jira{$k}=\@e;
        }
        close $f or die $p;
        sleep($pace/1000);
    }
}
print "issue,repo,dataset,lines,distinct_lines,severities,full_dates,offset_dates,repeated_threads,repeated_ids,timed_ids,id_mentions,bracket_threads\n";
for my $k (@order) {
    die "missing $k" unless exists $jira{$k};
    print join(',',$k,@{$cases{$k}}[0,1],@{$jira{$k}}),"\n";
}
