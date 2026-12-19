use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines);
use LogEvidence qw(evidence);
use NamedLogs qw(named_files recover);
use Time::HiRes qw(sleep);
use JSON::PP;

my ($root,$pace,$mode) = @ARGV;
die "unexpected mode" if defined $mode && $mode ne '--names' && $mode ne '--sites';
$ENV{GIT_NO_LAZY_FETCH}=1;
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
        my ($k,$repo,$sha,undef,undef,$count,$parent,$fix,$files)=@_;
        return unless exists $cases{$k};
        die "pair $k" if exists $fields{$k} || "@{$cases{$k}}" ne "$repo $wave $parent";
        $fields{$k}=[$sha,$count,$fix,$files];
    });
}
for my $dir (sort keys %want) {
    my $ids=encode_json($want{$dir});
    for my $p (sort glob("$root/$dir/*.json")) {
        open my $f,'-|','jq','-c','--argjson','ids',$ids,'.issues[] | select($ids[.key]) | [.key,.fields]', $p or die $!;
        while (<$f>) {
            my ($k,$r)=@{decode_json($_)};
            die "hash $k" unless !exists $jira{$k} && digest($r) eq $fields{$k}[0];
            my @lines=log_lines($r->{description});
            die "logs $k" unless @lines==$fields{$k}[1];
            if (($mode//'') eq '--sites') {
                $jira{$k}=recover($root,$cases{$k},\@lines);
                next;
            }
            my @e=$mode ? named_files($root,$cases{$k},$fields{$k},\@lines) : evidence(@lines);
            $jira{$k}=\@e;
        }
        close $f or die $p;
        sleep($pace/1000);
    }
}
if (($mode//'') eq '--sites') {
    print "issue\tpath\tline\tbyte_column\tlevel\tclass_binding\talternatives\n";
    for my $k (@order) {
        die "missing $k" unless exists $jira{$k};
        print join("\t",$k,@$_),"\n" for @{$jira{$k}};
    }
    exit 0;
}
print $mode ? "issue,repo,dataset,modified,stem,qualified,prefix,missing_package\n" :
    "issue,repo,dataset,lines,distinct_lines,severities,full_dates,offset_dates,repeated_threads,repeated_ids,timed_ids,id_mentions,bracket_threads\n";
for my $k (@order) {
    die "missing $k" unless exists $jira{$k};
    print join(',',$k,@{$cases{$k}}[0,1],@{$jira{$k}}),"\n";
}
