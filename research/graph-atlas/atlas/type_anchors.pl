use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use ReportFields qw(fields);
use ApacheFields qw(digest production);
use ReportChannels qw(observations);
use HTML::Entities qw(decode_entities);
use Digest::SHA ();

sub positions {
    my $text=shift;
    my %ids;
    my $n=0;
    while ($text=~/\b([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)\)/gu) {
        my ($class,$name,$file,$line)=($1,$2,$3,0+$4);
        next unless $line>0 && $line<2**31;
        $name=(split /[.\$]/,$class,-1)[-1] if $name eq '<init>';
        $name=(split /\$/,$name,-1)[1] if $name=~/^lambda\$/;
        ++$ids{"$file\t$name\t$line"};
        ++$n;
    }
    return ($n,\%ids);
}

my $root=shift or die 'expected intake 20 mirrors';
my $detail=@ARGV && $ARGV[0] eq '--paths' && shift;
die 'arguments' if @ARGV;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $c=index_by('results/twentieth-census.csv','issue');
my $p=index_by('results/twentieth-pairs.csv','issue');
my $q=index_by('whole/results/twentieth/quality.csv','issue');
my $roots=index_by('whole/results/twentieth/root-counts.csv','issue');
die 'size' unless keys(%$roots)==39;
print $detail ? "issue,parent,file_sha256,production\n" :
    "issue,repo,lines,log_root,stack_root,positions,frame_records,rejected,brackets,qualified,unique,ambiguous,missing,production,paths_sha256,all_records,body_positions,shared,graph_only,body_only\n";
for my $k(sort keys %$roots) {
    my $r=$roots->{$k};
    my $g=delete $c->{$k} or die $k;
    my $x=delete $p->{$k} or die $k;
    my $v=delete $q->{$k} or die $k;
    die $k if grep {$_->{repo} ne $r->{repo}} ($g,$x,$v);
    die $k if grep {$_->{parent} ne $r->{parent}} ($g,$x);
    my $f=fields($root,$k);
    die "$k hash" unless digest($f) eq $x->{fields_sha256};
    my $text=$f->{description};
    my ($logs,undef,$frames)=observations($text);
    my @lines=@$logs;
    my ($count,$graph)=positions(scalar decode_entities(scalar decode_entities($text)));
    my ($total,$body)=positions(join("\n",@$frames));
    my $shared=grep {exists $graph->{$_}} keys %$body;
    my $graph_only=grep {!exists $body->{$_}} keys %$graph;
    my $body_only=grep {!exists $graph->{$_}} keys %$body;
    die "$k graph ".scalar(keys %$graph)." $r->{frames}" unless keys(%$graph)==$r->{frames};
    die "$k frames" unless $total==@$frames && $total==$v->{frame_records};
    die "$k lines" unless @lines==$x->{logs} && @lines==$v->{accepted};
    my (%java,%wanted,%hits);
    for (@lines){
        for my $name (/\b((?:[a-z][A-Za-z0-9_]*\.){2,}[A-Z][A-Za-z0-9_]*)\b/g) {
            $name=~tr{.}{/};
            $wanted{"$name.java"}=1;
        }
    }
    open my $h,'-|','git','-C',"$root/$r->{repo}.git",'ls-tree','-rz','--full-tree',$r->{parent} or die $!;
    {
        local $/="\0";
        while (<$h>) {
            chomp;
            next unless /^100(?:644|755) blob ([0-9a-f]{40})\t(.*\.java)\z/s;
            $java{$2}=$1;
        }
    }
    close $h or die "$k tree";
    my $hash=Digest::SHA->new(256);
    for my $file(sort keys %java) {
        $hash->add("$java{$file}  $file\n");
        for my $suffix(keys %wanted) {
            push @{$hits{$suffix}},$file if $file eq $suffix || $file=~m{/\Q$suffix\E\z};
        }
    }
    die "$k manifest" unless keys(%java)==$g->{regular_java} && $hash->hexdigest eq $g->{java_manifest_sha256};
    my ($ambiguous,$missing,$prod)=(0,0,0);
    my @paths;
    for my $suffix(sort keys %wanted){
        if (!$hits{$suffix}) {++$missing;next}
        if (@{$hits{$suffix}}>1) {++$ambiguous;next}
        my $file=$hits{$suffix}[0];
        push @paths,$file;
        ++$prod if production($file,'twentieth');
    }
    my $brackets=$v->{rejected_bracket_level}+$v->{rejected_level_bracket};
    if ($detail) {
        print join(',', $k,$r->{parent},Digest::SHA::sha256_hex($_),production($_,'twentieth')?1:0),"\n" for sort @paths;
        next;
    }
    print join(',', $k,$r->{repo},scalar @lines, @$r{qw(logger stack frames)},$v->{frame_records},$v->{format_rejected},
               $brackets,scalar keys %wanted,scalar @paths,$ambiguous,$missing,$prod,
               Digest::SHA::sha256_hex(join('',map {"$_\n"} sort @paths)),
               $count,scalar keys %$body,$shared,$graph_only,$body_only),"\n";
}
die 'join' if keys %$c || keys %$p || keys %$q;
